"""Probe the exact local WorkBuddy stdio configuration using the MCP SDK."""
import asyncio
import json
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    entry = json.loads((Path.home()/'.workbuddy/mcp.json').read_text('utf-8-sig'))['mcpServers']['blender-lab']
    assert not entry['disabled']
    server = StdioServerParameters(command=entry['command'], args=entry['args'])
    async with stdio_client(server) as (read,write):
        async with ClientSession(read,write) as session:
            hello = await session.initialize()
            names = [t.name for t in (await session.list_tools()).tools]
            assert {'get_objects_summary','execute_blender_code'} <= set(names)
            summary = await session.call_tool('get_objects_summary',{})
            assert not summary.isError and 'Cube' in summary.content[0].text, summary
            result = await session.call_tool('execute_blender_code',{'code':
                'import bpy\nresult = dict(version=bpy.app.version_string, background=bpy.app.background, mesh=len(bpy.data.meshes))'})
            assert not result.isError and '5.3.0' in result.content[0].text, result
            print(json.dumps(dict(server=hello.serverInfo.name,tools=len(names),probe=result.content[0].text)))


asyncio.run(asyncio.wait_for(main(),60))
