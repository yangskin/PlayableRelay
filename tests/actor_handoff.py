"""Check that ambiguous actors, missing fields and partial UE values never compare as equal."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import ue_actor_handoff as handoff


project = Path('fixture.uproject').resolve()
request = handoff.selector({'map':'/Game/Maps/Bridge', 'actor':'BP_Bridge_C_0', 'properties':['OpenB']})
identity = {'project_file':str(project), 'pid':123, 'editor_map':request['map']}
actor = {'name':request['actor'], 'class':'BP_Bridge_C'}
prop = {'name':'OpenB', 'type':'Float', 'value':3.25}


@asynccontextmanager
async def session(_):
    yield object()


def exercise(actors, properties, *, final_identity=identity, failure=None):
    identities = iter([identity, final_identity])

    async def action(_, name, params):
        if name == 'editor.get_project_identity':
            return next(identities)
        if name == 'editor.get_actors':
            return {'actors':actors}
        assert name == 'editor.get_actor_properties'
        assert params == {'name':request['actor'], 'detailed':True}
        return dict(actor, properties=properties)

    with patch.object(handoff, 'editor_session', session), patch.object(handoff, 'read_action', action):
        try:
            data = asyncio.run(handoff.observe(project, request))
        except handoff.SopError as error:
            assert failure and error.code == failure, error.code
        else:
            assert not failure and data['properties'] == {'OpenB':{'type':'Float', 'value':3.25}}


exercise([actor], [prop])
exercise([], [prop], failure='actor_missing')
exercise([actor, actor], [prop], failure='actor_ambiguous')
exercise([actor], [], failure='actor_property_missing')
exercise([actor], [prop,prop], failure='actor_property_ambiguous')
exercise([actor], [dict(prop, type='Array(Float)', value=[1,2])], failure='actor_property_not_comparable')
exercise([actor], [dict(prop, type='Int64', value=2**53)], failure='actor_property_not_comparable')
exercise([actor], [prop], final_identity=dict(identity, pid=456), failure='actor_world_changed')
print('ACTOR_HANDOFF_CONTRACT_OK')
