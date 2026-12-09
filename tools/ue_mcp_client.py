"""Call the bound UEEditorMCP stdio server from a script or an agent."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_mcp_session import open_session, extended_path


async def call(session, tool, arguments, *, images=None):
    if tool == 'list_tools':
        tools = await session.list_tools()
        return {'success': True, 'tools': [t.model_dump(exclude_none=True) for t in tools.tools]}
    result = await session.call_tool(tool, arguments)
    if images is not None:
        images.extend(item for item in result.content if item.type == 'image')
    text = '\n'.join(block.text for block in result.content if block.type == 'text')
    if result.isError:
        return {'success': False, 'error': 'mcp_tool_error', 'message': text}
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError('Expected an object from UEEditorMCP.')
    return data


def connect(project):
    descriptor = Path(project).resolve(strict=True)
    return open_session(descriptor, 'ue-editor-mcp', environment={'UE_MCP_PROJECT': str(descriptor)}, timeout_seconds=7200)


async def invoke(project, tool, arguments):
    async with connect(project) as session:
        if tool == 'ue_actions_run':
            schema = await call(session, 'ue_actions_schema', {'action_id': arguments['action_id']})
            if not schema.get('success'):
                return schema
        return await call(session, tool, arguments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--tool', choices=['list_tools','ue_ping','ue_actions_schema','ue_actions_search',
                                        'ue_actions_run','ue_batch','ue_logs_tail','ue_resources_read'])
    mode.add_argument('--action', help='Invoke a discovered action ID.')
    mode.add_argument('--workflow', help='Run a project workflow and preserve its output and exit code.')
    args = parser.add_mutually_exclusive_group()
    args.add_argument('--arguments-json', default='{}')
    args.add_argument('--args-file', type=Path)
    opts = parser.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    try:
        data = json.loads(extended_path(opts.args_file).read_text(encoding='utf-8-sig') if opts.args_file else opts.arguments_json)
        if not isinstance(data, dict):
            raise ValueError('Expected a JSON object.')
        if opts.workflow or opts.action:
            action = opts.action or 'project.' + opts.workflow.replace('-', '_')
            tool, data = 'ue_actions_run', {'action_id': action, 'params': data}
        else:
            tool = opts.tool
        result = asyncio.run(invoke(opts.project, tool, data))
        if opts.workflow and result.get('stdout'):
            print(result['stdout'].rstrip('\r\n'))
        else:
            print(json.dumps(result, ensure_ascii=False))
        return int(result.get('exitCode', 0 if result.get('success') else 1))
    except Exception as exc:
        while getattr(exc, 'exceptions', None):
            exc = exc.exceptions[0]
        print(json.dumps({'success': False, 'error': 'editor_mcp_unavailable', 'message': str(exc),
                          'recovery': 'Configure the project UEEditorMCP server and retry the same named operation.'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
