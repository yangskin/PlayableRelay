"""Read the standalone Unreal Insights MCP server's schemas without opening a trace.

Run with the MCP Python SDK on Windows. This check does not take a project.
"""
import argparse
import asyncio
from datetime import timedelta
import json
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def discover(engine, output):
    version = json.loads((engine / 'Engine/Build/Build.version').read_text('utf-8-sig'))
    binary = (engine / 'Engine/Binaries/Win64/UnrealInsightsMCP.exe').resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    params = StdioServerParameters(command=str(binary), args=[], cwd=output)
    with (output / 'insights.stderr.log').open('w', encoding='utf-8') as log:
        async with stdio_client(params, errlog=log) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30)) as client:
                hello = await client.initialize()
                tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                assert not tools['list_toolsets'].inputSchema.get('required')
                assert tools['describe_toolset'].inputSchema['required'] == ['toolset_name']
                assert tools['call_tool'].inputSchema['required'] == ['tool_name']

                async def query(name, args):
                    result = await client.call_tool(name, args)
                    if result.isError:
                        raise RuntimeError(f'{name} failed: {result.content}')
                    return ''.join(item.text for item in result.content if item.type == 'text')

                listing = await query('list_toolsets', {})
                groups = {}
                for line in listing.splitlines():
                    if line.startswith('- '):
                        name = line[2:].split(':', 1)[0]
                        groups[name] = json.loads(await query('describe_toolset', {'toolset_name': name}))
                assert not groups['trace-session']['server_info']['inputSchema'].get('required')
                info = json.loads(await query('call_tool', {
                    'toolset_name': 'trace-session', 'tool_name': 'server_info', 'arguments': {}}))
                assert info['name'] == hello.serverInfo.name == 'UnrealInsightsMCP'
                assert info['changelist'] == version['Changelist']
                receipt = {'initialization': hello.model_dump(exclude_none=True),
                           'tools': [tool.model_dump(exclude_none=True) for tool in tools.values()],
                           'toolsets': groups, 'server_info': info}
                (output / 'insights-schema.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
                print('INSIGHTS_MCP_OK', info['version'], info['changelist'], len(groups), sum(map(len, groups.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(discover(args.engine, args.output.resolve()))
