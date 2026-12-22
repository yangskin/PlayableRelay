"""Launch an MCP server with the embedded Python's isolated path configuration."""
import json
import os
from pathlib import Path
import re
import runpy
import sys

source, packages, module, *arguments = sys.argv[1:]

local = Path(__file__).resolve().parent
if (local.parent / 'state/mcp-runtime-pending.json').exists():
    raise RuntimeError('Complete the pending MCP runtime transaction and reconnect.')
active = local / 'generation.json'
if active.is_file():
    key = json.loads(active.read_text('utf-8'))['generation']
    if not re.fullmatch(r'[0-9a-f]{64}', key):
        raise ValueError('Invalid managed MCP generation.')
    generation = local / 'generations' / key
    lock = json.loads((local.parent / 'runtime/offline/dev-mcp.lock.json').read_text('utf-8-sig'))
    if module == 'servers.memory_server':
        source = str(generation / ('memory-' + lock['memory']['revision']))
    elif module == 'ue_editor_mcp.server_unified':
        source = str(generation / ('editor-' + lock['editor']['revision']) / 'Python')
    packages = str(generation / 'python-packages')
sys.argv = [module, *arguments]
sys.path[:0] = [source, packages]
sys.path[:0] = [os.path.join(packages, 'win32'), os.path.join(packages, 'win32', 'lib')]
if hasattr(os, 'add_dll_directory'):
    _dll_directory = os.add_dll_directory(os.path.join(packages, 'pywin32_system32'))
if module == 'servers.memory_server':
    # Suppress MCP request bookkeeping, while retaining warnings and errors.
    import logging
    logging.getLogger('mcp.server.lowlevel.server').setLevel(logging.WARNING)
    # Preserve explicitly configured upstream identities; only replace the OS-name fallback.
    from pathlib import Path
    from servers.memory_server.dependency_guard import ensure_ready
    from servers.memory_server.server_descriptions import SERVER_NAME
    ensure_ready(SERVER_NAME)
    from servers.memory_server import memory_config, memory_journal
    # The pinned upstream publishes the immutable clone ID with atomic replace,
    # but normally opens a writable lock inside .git even to read an existing ID.
    # Workspace sandboxes can read Git metadata without permission to mutate it.
    # Retain the upstream common-dir resolver, locked creation and journal locks.
    import re
    create_or_read_replica = memory_journal.get_replica_id

    def project_replica_id(repo_root):
        target = memory_journal.replica_home(repo_root) / 'memory-replica-id'
        try:
            value = target.read_text(encoding='ascii').strip()
        except FileNotFoundError:
            return create_or_read_replica(repo_root)
        if not re.fullmatch(r'[0-9a-f]{32}', value):
            raise ValueError('Invalid Memory replica ID. Restore the original identity before writing.')
        return value

    memory_journal.get_replica_id = project_replica_id
    from servers.memory_server import memory_prepare
    memory_prepare.get_replica_id = project_replica_id
    # The bundled Memory server has no project instructions in its handshake.
    # Preserve upstream text if a subsequent compatible pin supplies its own.
    from servers.memory_server import server as memory_server
    upstream_create = memory_server.create_server

    def create_project_memory_server(config):
        server = upstream_create(config)
        guidance = (
            'Start each development task with memory_read(operation="task_context", user_goal=the current request). '
            'Retain context_token and task_id. After every development change, even without a commit, use memory_write(operation="record") '
            'to save a verified project decision, changed paths, evidence and remaining work. Use scope="project_shared" '
            'and distill=false for shared decisions. Check ok and read the record back with memory_read(get) using its path and record_id from a fresh connection. '
            'Follow next_line and next_column to the end, verify the record ID and body SHA-256. On resume use latest_memories without the new task_id, then get by ID. '
            'Use memory_write(operation="checkpoint") for resumable work. Remote memory_task_sync requires a connected Memory Hub.'
        )
        server.instructions = '\n\n'.join(filter(None, (server.instructions, guidance)))
        return server

    memory_server.create_server = create_project_memory_server
    # New upstream configuration is deterministic and offline by default.
    # Existing project configuration remains authoritative and is not edited.
    defaults = memory_config.DEFAULT_CONFIG_CONTENT['key_documents']
    defaults['renderers']['prefer_order'] = ['deterministic']
    defaults['auto_rebuild']['llm_gate'] = 'off'
    defaults['auto_team_settlement']['llm_gate'] = 'off'
    memory_config.DEFAULT_CONFIG_CONTENT['llm_defaults']['enabled'] = False
    from servers.memory_server.memory_events import get_current_user_source
    root = Path(arguments[arguments.index('--root') + 1]) if '--root' in arguments else None
    current = get_current_user_source(root)
    if current.get('source') in ('default', 'env') and not os.environ.get('MEMORY_MCP_USER'):
        # Upstream Hub accepts local user_id as well as user_name; align the
        # event identity with that pre-existing explicit setting if present.
        import json
        configured = None
        local_config = root / 'MCP' / 'Memory' / 'user_config.local.json' if root else None
        if local_config and local_config.is_file():
            try:
                local_data = json.loads(local_config.read_text(encoding='utf-8-sig'))
                candidate = local_data.get('user_id') if isinstance(local_data, dict) else None
                if isinstance(candidate, str) and candidate.strip():
                    configured = candidate.strip()
            except (OSError, UnicodeError, ValueError):
                pass
        if configured:
            os.environ['MEMORY_MCP_USER'] = configured
        else:
            sys.path.insert(0, os.path.dirname(__file__))
            from task_memory_identity import identity
            os.environ['MEMORY_MCP_USER'] = identity()
if os.name == 'nt' and module == 'servers.memory_server' and any(a.startswith('\\\\?\\') for a in arguments):
    # Upstream strips the extended prefix after resolving paths. Keep it for
    # both candidates and allowed roots, preserving the existing containment
    # checks while allowing the journal to exceed Windows MAX_PATH.
    from servers.memory_server import memory_paths
    from pathlib import Path
    def _normalize_long_path(path):
        value = str(path.resolve())
        if not value.startswith('\\\\?\\'):
            value = ('\\\\?\\UNC\\' + value[2:]) if value.startswith('\\\\') else ('\\\\?\\' + value)
        return Path(value)
    memory_paths._normalize_path = _normalize_long_path
if module == 'ue_editor_mcp.server_unified' and os.environ.get('UE_MCP_PROJECT'):
    import logging
    logging.basicConfig(level=logging.WARNING)
    from pathlib import Path
    import json
    from ue_editor_mcp import server_unified, connection

    project = Path(os.environ['UE_MCP_PROJECT'])
    marker = project.parent / 'Plugins/UEEditorMCP/.playablerelay-revision'
    if marker.is_file() and marker.read_text('utf-8-sig').strip().endswith((':project-port-v1', ':project-port-v2', ':project-port-v3', ':project-port-v4')):
        class ProjectConnection(connection.PersistentUnrealConnection):
            def connect(self):
                with self._lock:
                    if not self.is_connected:
                        try:
                            endpoint = json.loads((project.parent / '.playablerelay/mcp/editor-endpoint.json').read_text('utf-8-sig'))
                            port = endpoint['port']
                            if type(port) is not int or not 1 <= port <= 65535:
                                return False
                            self.config.port = port
                        except (OSError, KeyError, ValueError, TypeError):
                            return False
                    return super().connect()

        connection._global_connection = ProjectConnection()
    # The pinned 5.9 plugin already implements these reflected-property options.
    # Advertise them to bound clients while keeping their installed plugin and project binding.
    actor_schema = server_unified.get_registry().get('editor.get_actor_properties').input_schema['properties']
    actor_schema.setdefault('detailed', {'type':'boolean', 'default':False,
                                        'description':'Include reflected property values, types, categories and editability.'})
    actor_schema.setdefault('editable_only', {'type':'boolean', 'default':False,
                                             'description':'With detailed=true, return only properties marked editable.'})
    actor_schema.setdefault('category', {'type':'string',
                                        'description':'With detailed=true, keep properties whose category contains this text.'})
    sys.path.insert(0, os.path.dirname(__file__))
    sys.path.insert(1, str(local.parent / 'runtime' / 'tools'))
    from ue_mcp_workflows import register
    register(server_unified, os.environ['UE_MCP_PROJECT'])
    server_unified.main()
elif module == 'servers.memory_server':
    raise SystemExit(memory_server.main())
else:
    runpy.run_module(module, run_name="__main__")
