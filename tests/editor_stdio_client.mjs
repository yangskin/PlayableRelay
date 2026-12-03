// Independent MCP client. Reads the project's vendor-neutral configuration.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as delay } from 'node:timers/promises';

const [projectArg, mode, task] = process.argv.slice(2);
assert(projectArg && (mode === '--compare-actor' ? task : !task && (!mode || mode === '--live')),
    'Pass a .uproject and optionally --live or --compare-actor <recorded task>.');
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
function request(method, params = {}, timeout = 45000) {
    const id = ++sequence;
    return new Promise((resolve, reject) => {
        const timer = setTimeout(() => { pending.delete(id); reject(new Error('Timed out: ' + method)); }, timeout);
        pending.set(id, { resolve, reject, timer });
        send(method, params, id);
    });
}
async function tool(name, args, timeout) {
    const result = await request('tools/call', { name, arguments: args }, timeout);
    assert(!result.isError, 'MCP tool protocol error');
    const body = JSON.parse(result.content.filter(block => block.type === 'text').map(b => b.text).join('\n'));
    assert(body.success, JSON.stringify(body).slice(0,500));
    return { body, images: result.content.filter(b => b.type === 'image') };
}
const run = (action_id, params = {}, timeout) => tool('ue_actions_run', { action_id, params }, timeout);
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
    if (mode === '--compare-actor') {
        const action_id = 'project.compare_actor_properties';
        const { body:schema } = await tool('ue_actions_schema', { action_id });
        assert.deepEqual(schema.input_schema.required, ['task']);
        const { body:receipt } = await run(action_id, { task }, 180000);
        assert.equal(receipt.status, 'matched');
        assert.equal(receipt.task, task);
        summary.handoff = receipt;
    }
    if (mode === '--live') {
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
        const clip = await run('project.capture_gameplay', { duration:3, frameRate:3 }, 180000);
        const receipt = clip.body.receipt;
        assert.equal(receipt.status, 'passed');
        assert.equal(receipt.editorPid, identity.pid);
        assert(receipt.video.frames >= 3 && receipt.video.frames === receipt.frameSequence.sampleCount);
        const artifacts = path.dirname(receipt.report);
        const mp4 = await readFile(path.join(artifacts, receipt.video.file));
        assert.equal(createHash('sha256').update(mp4).digest('hex'), receipt.video.sha256);
        const log = await readFile(path.join(artifacts, receipt.timeline.file));
        assert.equal(createHash('sha256').update(log).digest('hex'), receipt.timeline.sha256);
        assert(JSON.parse(log).markers.some(row => row.message.includes(receipt.runId)));
        summary.shortClip = { runId:receipt.runId, frames:receipt.video.frames, width:receipt.video.width,
            height:receipt.video.height, sha256:receipt.video.sha256, timelineSha256:receipt.timeline.sha256 };
    }
    console.log(JSON.stringify(summary));
} finally {
    child.stdin.end();
}
