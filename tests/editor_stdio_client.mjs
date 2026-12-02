// Independent MCP client. Reads the project's vendor-neutral configuration.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as delay } from 'node:timers/promises';

const [projectArg, mode] = process.argv.slice(2);
assert(projectArg && (!mode || mode === '--live'), 'Pass a .uproject and optionally --live.');
const project = path.resolve(projectArg);
const directory = path.dirname(project);
const config = JSON.parse(await readFile(path.join(directory, '.playablerelay/mcp/stdio.json'), 'utf8'));
const entry = config.mcpServers['ue-editor-mcp'];
assert.equal(path.resolve(entry.env.UE_MCP_PROJECT).toLowerCase(), project.toLowerCase());
const child = spawn(entry.command, entry.args, {
    cwd: directory, env: { ...process.env, ...entry.env }, windowsHide: true, stdio: ['pipe','pipe','inherit'],
});
const pending = new Map();
let sequence = 0;
const lines = createInterface({ input: child.stdout });
lines.on('line', line => {
    const reply = JSON.parse(line);
    if (reply.id === undefined) return;
    const waiter = pending.get(reply.id);
    if (!waiter) return;
    pending.delete(reply.id);
    clearTimeout(waiter.timer);
    if (reply.error) waiter.reject(new Error(JSON.stringify(reply.error)));
    else waiter.resolve(reply.result);
});
child.on('exit', () => {
    for (const waiter of pending.values()) {
        clearTimeout(waiter.timer);
        waiter.reject(new Error('MCP server exited before returning the requested result.'));
    }
    pending.clear();
});
function send(method, params, id) {
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
}
function request(method, params = {}) {
    const id = ++sequence;
    return new Promise((resolve, reject) => {
        const timer = setTimeout(() => { pending.delete(id); reject(new Error('Timed out: ' + method)); }, 45000);
        pending.set(id, { resolve, reject, timer });
        send(method, params, id);
    });
}
async function tool(name, args) {
    const result = await request('tools/call', { name, arguments: args });
    assert(!result.isError, 'MCP tool protocol error');
    const body = JSON.parse(result.content.filter(block => block.type === 'text').map(b => b.text).join('\n'));
    assert(body.success, JSON.stringify(body).slice(0,500));
    return { body, images: result.content.filter(b => b.type === 'image') };
}
const run = (action_id, params = {}) => tool('ue_actions_run', { action_id, params });
try {
    const init = await request('initialize', { protocolVersion: '2025-11-25', capabilities: {},
        clientInfo: { name: 'relay-node-stdio-test', version: '1' } });
    send('notifications/initialized', {});
    const list = await request('tools/list');
    assert.equal(list.tools.length, 7);
    const required = ['project.capture_gameplay','project.capture_editor_viewport','editor.get_project_identity',
        'editor.import_static_mesh','editor.set_asset_thumbnail','editor.export_asset_thumbnail','capture.editor_frame'];
    for (const action_id of required) await tool('ue_actions_schema', { action_id });
    const summary = { status:'passed', client:'Node stdio JSON-RPC', protocol:init.protocolVersion, tools:list.tools.length,
        schemas:required, live:Boolean(mode) };
    if (mode) {
        const { body:identity } = await run('editor.get_project_identity');
        assert.equal(path.resolve(identity.project_file).toLowerCase(), project.toLowerCase());
        const { body:job } = await run('capture.editor_frame', { arguments:{} });
        assert(job.jobId);
        let reply;
        const deadline = Date.now()+45000;
        do {
            await delay(125);
            reply = await run('capture.poll', { jobId:job.jobId });
        } while (reply.body.state === 'pending' && Date.now() < deadline);
        assert.equal(reply.body.state, 'completed');
        try {
            assert.equal(reply.images[0].mimeType, 'image/png');
            const png = Buffer.from(reply.images[0].data, 'base64');
            assert.equal(png.subarray(0,8).toString('hex'), '89504e470d0a1a0a');
            Object.assign(summary, { engine:identity.engine_version, map:identity.editor_map, pid:identity.pid,
                width:png.readUInt32BE(16), height:png.readUInt32BE(20), imageSha256:createHash('sha256').update(png).digest('hex') });
        } finally {
            await run('capture.release', { jobId:job.jobId });
        }
    }
    console.log(JSON.stringify(summary));
} finally {
    child.stdin.end();
}
