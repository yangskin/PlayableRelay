"""Run on a disposable, deployed neutral project via its bound MCP, never by launching UE directly."""
import argparse
import asyncio
import json
from pathlib import Path
import sys


async def check(project, output, keyword=None, expect_sign_in=False):
    sys.path.insert(0, str(project.parent / '.playablerelay/runtime/tools'))
    from ue_mcp_client import connect, call
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    async with connect(project) as session:
        async def action(name, params, label=None, success=True):
            schema = await call(session, 'ue_actions_schema', {'action_id': name})
            assert schema.get('success'), schema
            response = await call(session, 'ue_actions_run', {'action_id':name, 'params':params})
            results[label or name] = response
            (output / 'native-live.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
            assert response.get('success') is success, (name, str(response)[:500])
            return response

        async def native(name, args, label, access='read'):
            schema = await action('project.native_schema', {'tool':name}, label + '-schema')
            assert schema['schema']['annotations']['accessMode'] == access
            data = await action('project.native_call', {'tool':name, 'arguments':args, 'access':access}, label)
            assert data['provider'] == 'epic-unreal-mcp' and data['pid'] == opened['pid']
            return data

        opened = (await action('project.open_editor', {'Mode':'offscreen'}))['receipt']
        try:
            identity = await action('editor.get_project_identity', {})
            identity = identity.get('data', identity)
            assert identity['pid'] == opened['pid'] and Path(identity['project_file']).resolve() == project
            status = await action('project.native_status', {})
            assert status['pid'] == opened['pid'] and status['toolCount'] > 0 and not status['missingFab']
            group = 'FabToolset.FabToolset.'
            search = await action('project.native_search', {'query':'FabToolset'})
            assert group + 'SearchFabListings' in {r['tool'] for r in search['tools']}
            alias = await action('editor.get_selected_assets', {})
            assert alias['provider'] == 'epic-unreal-mcp' and alias['tool'].endswith('.GetSelectedAssets')
            assert alias['pid'] == opened['pid']
            for label, tool, field in (
                ('compile', 'BlueprintToolsets.BlueprintToolset.CompileBlueprint', 'blueprint'),
                ('open-asset', 'EditorToolset.EditorAppToolset.OpenEditorForAsset', 'assetPath'),
            ):
                definition = await action('project.native_schema', {'tool':tool}, label + '-schema')
                assert definition['schema']['annotations']['accessMode'] == 'write', definition
                assert field in definition['schema']['inputSchema']['properties'], definition
            exists = await native('EditorToolset.AssetToolset.Exists', {'path':'/Game/Maps/RelayStart'}, 'exists')
            assert exists['nativeResult']['returnValue'] is True, exists
            missing = await action('project.native_call', {'tool':'Missing.Tool.DoesNotExist'}, 'missing', False)
            assert missing['error'] == 'native_tool_missing'
            if opened['status'] == 'started':
                await native('EditorToolset.EditorAppToolset.ShowNotification',
                             {'message':'PlayableRelay MCP validation'}, 'notification', 'write')
            if keyword:
                listings = await native(group + 'SearchFabListings',
                                        {'keywords':keyword, 'bFreeOnly':True, 'count':4}, 'listings')
                rows = listings['fab']['results']
                assert 1 <= len(rows) <= 4 and all(row['free'] and row['listingId'] for row in rows)
                listing_id = rows[0]['listingId']
                sellers = await native(group + 'SearchFabSellers', {'sellerName':'Quixel', 'count':2}, 'sellers')
                assert sellers['fab']['results'][0]['sellerId']
                tool = group + 'GetFabListingDetails'
                if expect_sign_in:
                    schema = await action('project.native_schema', {'tool':tool}, 'details-schema')
                    assert schema['schema']['annotations']['accessMode'] == 'read'
                    denial = await action('project.native_call', {'tool':tool, 'arguments':{'listingId':listing_id}},
                                          'details', False)
                    assert denial['provider'] == 'epic-unreal-mcp' and 'fallbackReason' not in denial, denial
                    assert denial['error'] == 'native_request_failed' and 'Not signed in to Fab' in denial['message'], denial
                    print('FAB_DETAILS_SIGN_IN_REQUIRED')
                else:
                    details = await native(tool, {'listingId':listing_id}, 'details')
                    assert listing_id in json.dumps(details['fab'])
                    print('FAB_DETAILS_ID_VERIFIED')
        finally:
            if opened['status'] == 'started':
                await action('editor.request_shutdown', {'expected_pid': opened['pid'], 'force':False})
    print('NATIVE_LIVE_OK', output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--project', required=True, type=Path)
    cli.add_argument('--output', required=True, type=Path)
    cli.add_argument('--fab-keyword', help='Opt in to public Fab search and a listing detail lookup.')
    cli.add_argument('--expect-fab-sign-in-required', action='store_true',
                     help='On a signed-out test editor, require an explicit Fab login denial for details.')
    args = cli.parse_args()
    if args.expect_fab_sign_in_required and not args.fab_keyword:
        cli.error('--expect-fab-sign-in-required requires --fab-keyword')
    asyncio.run(check(args.project.resolve(strict=True), args.output.resolve(), args.fab_keyword,
                      args.expect_fab_sign_in_required))
