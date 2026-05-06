import sys
import asyncio
import logging
import argparse

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from config import TEST_URL, TEST_TIMEOUT, MAX_CONCURRENT, LOG_LEVEL
from sources import ALL_SOURCES, fetch_all_proxies
from validator import validate_proxies
from pool import ProxyPool

console = Console()

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("proxy-fetcher")


def setup_logging(verbose: bool):
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)


async def cmd_fetch(args):
    console.print(Panel("[bold cyan]开始爬取免费代理[/bold cyan]"))

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("正在爬取代理源...", total=None)
        proxies = await fetch_all_proxies()
        progress.update(task, description=f"爬取完成，共 {len(proxies)} 个代理")

    if not proxies:
        console.print("[red]未获取到任何代理[/red]")
        return

    console.print(f"\n[green]共获取到 {len(proxies)} 个待验证代理[/green]")
    console.print(Panel("[bold cyan]开始验证代理可用性[/bold cyan]"))

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(
            f"正在验证 {len(proxies)} 个代理...",
            total=None,
        )
        valid = await validate_proxies(
            proxies,
            test_urls=[args.test_url] if args.test_url else None,
            timeout=args.timeout or TEST_TIMEOUT,
            concurrency=args.concurrent or MAX_CONCURRENT,
        )
        progress.update(task, description=f"验证完成，{len(valid)} 个可用")

    pool = ProxyPool()
    pool.add(valid)

    if valid:
        _show_table(valid[:30])
        if len(valid) > 30:
            console.print(f"\n[dim]... 仅显示前 30 个，共 {len(valid)} 个可用代理[/dim]")

    stats = pool.stats()
    console.print(Panel(
        f"代理池总数: [bold]{stats['total']}[/bold]  |  "
        f"有效: [bold]{stats['valid']}[/bold]  |  "
        f"平均速度: [bold]{stats['avg_speed']}s[/bold]  |  "
        f"来源: {', '.join(stats['sources'])}",
        title="代理池状态",
    ))


async def cmd_validate(args):
    pool = ProxyPool()
    proxies = pool.get_all()
    if not proxies:
        console.print("[yellow]代理池为空，请先运行 fetch 命令[/yellow]")
        return

    console.print(f"[cyan]正在重新验证 {len(proxies)} 个代理...[/cyan]")
    valid = await validate_proxies(
        proxies,
        test_urls=[args.test_url] if args.test_url else None,
        timeout=args.timeout or TEST_TIMEOUT,
        concurrency=args.concurrent or MAX_CONCURRENT,
    )
    pool.add(valid)

    if valid:
        _show_table(valid[:30])
    else:
        console.print("[red]没有可用代理[/red]")


def cmd_list(args):
    pool = ProxyPool()
    if args.valid_only:
        proxies = pool.get_valid()
    else:
        proxies = pool.get_all()

    if not proxies:
        console.print("[yellow]代理池为空[/yellow]")
        return

    if args.protocol:
        proxies = [p for p in proxies if p.protocol == args.protocol]

    _show_table(proxies)


def cmd_stats(args):
    pool = ProxyPool()
    stats = pool.stats()
    table = Table(title="代理池统计")
    table.add_column("指标", style="cyan")
    table.add_column("值", style="green")
    table.add_row("总数", str(stats["total"]))
    table.add_row("有效", str(stats["valid"]))
    table.add_row("平均速度", f"{stats['avg_speed']}s")
    table.add_row("来源", ", ".join(stats["sources"]) or "无")
    console.print(table)


def cmd_get(args):
    pool = ProxyPool()
    proxy = pool.get_random(protocol=args.protocol)
    if proxy:
        console.print(f"[green]{proxy.url}[/green]  (速度: {proxy.speed}s, 来源: {proxy.source})")
    else:
        console.print("[red]没有可用代理[/red]")


def cmd_best(args):
    pool = ProxyPool()
    proxies = pool.get_best(n=args.n, protocol=args.protocol)
    if not proxies:
        console.print("[red]没有可用代理[/red]")
        return
    _show_table(proxies)


def cmd_clear(args):
    pool = ProxyPool()
    pool.clear()
    console.print("[green]代理池已清空[/green]")


def cmd_prune(args):
    pool = ProxyPool()
    pool.remove_dead(max_fail=args.max_fail)
    stats = pool.stats()
    console.print(f"[green]清理完成，剩余 {stats['total']} 个代理[/green]")


def cmd_export(args):
    pool = ProxyPool()
    proxies = pool.get_valid() if args.valid_only else pool.get_all()
    if not proxies:
        console.print("[yellow]代理池为空[/yellow]")
        return

    fmt = args.format
    output = args.output

    if fmt == "txt":
        lines = [p.url for p in proxies]
        content = "\n".join(lines)
    elif fmt == "csv":
        lines = ["host,port,protocol,speed,proxy_ip,source"]
        for p in proxies:
            lines.append(f"{p.host},{p.port},{p.protocol},{p.speed},{p.proxy_ip},{p.source}")
        content = "\n".join(lines)
    else:
        import json
        content = json.dumps([p.to_dict() for p in proxies], ensure_ascii=False, indent=2)

    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(content)
        console.print(f"[green]已导出 {len(proxies)} 个代理到 {output}[/green]")
    else:
        console.print(content)


def _show_table(proxies):
    table = Table(title="代理列表")
    table.add_column("#", style="dim", width=4)
    table.add_column("地址", style="cyan")
    table.add_column("协议", style="magenta")
    table.add_column("速度", style="green")
    table.add_column("出口IP", style="yellow")
    table.add_column("匿名度")
    table.add_column("国家")
    table.add_column("来源", style="dim")
    for i, p in enumerate(proxies, 1):
        table.add_row(
            str(i),
            f"{p.host}:{p.port}",
            p.protocol,
            f"{p.speed:.3f}s",
            p.proxy_ip or "-",
            p.anonymity or "-",
            p.country or "-",
            p.source,
        )
    console.print(table)


def main():
    parser = argparse.ArgumentParser(
        prog="proxy-fetcher",
        description="免费代理爬取与验证工具",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志输出")
    sub = parser.add_subparsers(dest="command", help="可用命令")

    p_fetch = sub.add_parser("fetch", help="爬取并验证代理，存入代理池")
    p_fetch.add_argument("--test-url", help="自定义测试URL")
    p_fetch.add_argument("--timeout", type=int, help="超时时间(秒)")
    p_fetch.add_argument("--concurrent", type=int, help="并发数")

    p_validate = sub.add_parser("validate", help="重新验证代理池中的代理")
    p_validate.add_argument("--test-url", help="自定义测试URL")
    p_validate.add_argument("--timeout", type=int, help="超时时间(秒)")
    p_validate.add_argument("--concurrent", type=int, help="并发数")

    p_list = sub.add_parser("list", help="列出代理池中的代理")
    p_list.add_argument("--valid-only", action="store_true", help="仅显示有效代理")
    p_list.add_argument("--protocol", choices=["http", "https", "socks4", "socks5"], help="按协议过滤")

    sub.add_parser("stats", help="查看代理池统计")

    p_get = sub.add_parser("get", help="随机获取一个可用代理")
    p_get.add_argument("--protocol", choices=["http", "https", "socks4", "socks5"], help="指定协议")

    p_best = sub.add_parser("best", help="获取速度最快的代理")
    p_best.add_argument("-n", type=int, default=10, help="返回数量")
    p_best.add_argument("--protocol", choices=["http", "https", "socks4", "socks5"], help="指定协议")

    sub.add_parser("clear", help="清空代理池")

    p_prune = sub.add_parser("prune", help="清理失效代理")
    p_prune.add_argument("--max-fail", type=int, default=5, help="最大失败次数阈值")

    p_export = sub.add_parser("export", help="导出代理列表")
    p_export.add_argument("--format", choices=["txt", "csv", "json"], default="txt", help="导出格式")
    p_export.add_argument("--output", "-o", help="输出文件路径")
    p_export.add_argument("--valid-only", action="store_true", help="仅导出有效代理")

    args = parser.parse_args()
    setup_logging(args.verbose)

    if not args.command:
        parser.print_help()
        return

    cmd_map = {
        "fetch": cmd_fetch,
        "validate": cmd_validate,
        "list": cmd_list,
        "stats": cmd_stats,
        "get": cmd_get,
        "best": cmd_best,
        "clear": cmd_clear,
        "prune": cmd_prune,
        "export": cmd_export,
    }

    handler = cmd_map.get(args.command)
    if handler:
        if asyncio.iscoroutinefunction(handler):
            asyncio.run(handler(args))
        else:
            handler(args)


if __name__ == "__main__":
    main()
