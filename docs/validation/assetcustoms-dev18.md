# AssetCustoms and model generation

The next plan succeeded. The bound UEEditor MCP imported a mesh, material and three textures, refused a duplicate destination, and exported one FBX and three TGAs with matching digests. The fifth 512 × 512 preview showed the blue ring with its opening and surface shading visible. Its SHA-256 was `317acadbc911af906cf4be8aae9b0a63403a46c4fb3775729cd26ed8c3b949d2`.

![Edited ring preview from UE 5.9](dev18-edited-ring.png)

## December 7 release checks

The final [dev18 runtime and initialization skill](https://github.com/yangskin/PlayableRelay/releases/tag/v0.2.0.dev18) and [1.0.9 clients](https://github.com/yangskin/PlayableRelay/releases/tag/clients-v1.0.9) supersede the earlier candidate hashes below.

| File | SHA-256 |
| --- | --- |
| PlayableRelay-0.2.0.dev18.zip | `5fa3dae1c6575757748144fc8b1e3be943ccd69a00d05456e3513c7f5aef8ae8` |
| playablerelay-init-0.2.0.dev18.zip | `2cff165715e35d31bfb58aaad9514a84570d16b3c46f1af4da5aa8a6746fc7e0` |
| playablerelay-workbuddy-1.0.9.zip | `703c254768558a30fb338330bf98af9668fec093a7f3ff9147a8bda158b6a438` |

The WorkBuddy package initially exceeded the portal limit by 1,096 bytes. Tuning LZMA2 reduced it to 2,998,252 bytes with the original initialization ZIP intact. A clean checkout reproduced the runtime, initialization and four client archives. Windows PowerShell ran the WorkBuddy entry point on a restricted PATH with the release URL unavailable. Both digest checks, local fallback and the 1.0.2 through 1.0.5 upgrade cases passed. Codex discovered the project skills in the deployed folder. Claude Code discovered the client skill. A native WorkBuddy 1.0.9 desktop installation and marketplace review remain separate checks.

The extracted init ZIP provisioned a new neutral UE 5.9 project. Independent verification returned `ready` with all nine checks passed and no next action. PIE report ID was `ec87a31edc8c409a929341f94401b9e1`. The bound MCP session verified Memory guidance with the LLM disabled, project and engine definitions, clangd with zero errors, 106 editor toolsets, viewport capture and gameplay capture.

A fresh Blender 5.3 run scaled the browser ring to half size (0.32 × 0.07 × 0.32 m), retaining 1,024 triangles. The first import plan reported `editor_session_active` immediately after shutdown was acknowledged. The acceptance client now waits up to one minute for this specific error on a read-only plan. It never repeats the write or forcibly closes an editor.

## December 6 candidate

The dev18 candidate uses independent code for single-material static assets. No P111 binaries, presets, proprietary paths, credentials, SP integration or GPL plugin files are bundled. The Blender Lab add-on and server install separately from [the GPL source repository](https://projects.blender.org/lab/blender_mcp) at revision `dbbf836ad4b1025f14a2b3b504c43903f39e0b04`. The creator entry is [unreal-model-generation](../../skills/unreal-model-generation/SKILL.md).

## Provider checks

The [Hy3D guide](https://cloud.tencent.com/document/product/1823/137181) and [Tripo guide](https://cloud.tencent.com/document/product/1823/137074) use the same Tencent TokenHub Bearer authentication and submit/query endpoints. The adapters select different face-count, image and PBR fields and read different completed output shapes. The [direct Tripo platform](https://platform.tripo3d.ai/docs/billing) has separate accounting. This integration only sends keys to TokenHub. Check [current charges](https://cloud.tencent.com/product/tokenhub) before submitting.

Two creator-authorized requests used the same text-only wooden stool prompt with 5000 requested faces and PBR. No project files or pictures were uploaded. Hy3D 3.1 accepted one job, polling resumed from the saved ID, and the GLB SHA-256 was `0a4211021dab549bc09e0c68cdcf76f3f66c882e63932bc20db2f46e71f02718`. Tripo 3.1 returned HTTP 402 at submission without a confirmed ID. No second submit was made. The [provider error reference](https://cloud.tencent.com/document/product/1823/131595) lists several billing and quota causes. The specific subcode and final charge were not established. The candidate now records numeric provider error codes when supplied. Tripo result parsing was tested with a simulated response. P1, P2 and image requests were checked offline only.

## Local and editor evidence

- In Blender 5.2, a single-material FBX with separate 16 × 16 images preserved a 12-triangle mesh, one UV set and one slot. The scaled dimensions were 0.5 × 1 × 1.5 m. OpenGL green 100 became DirectX 155 and ORM read back as (122, 63, 211). A multi-material input was refused.
- The generated stool had 5000 triangles and 2048 × 2048 BaseColor, Normal and metallic-roughness maps. The missing occlusion channel used white. In a separate UE 5.9.0 CL 60738873 project, the bound stdio server exposed both schemas. Planning, creation, duplicate refusal, export after reload and preview were exercised. The export yielded FBX, a material slot reference and three TGAs. Reprocessing with DirectX normals preserved all three normalized PNG hashes, triangle count and dimensions within 0.000001 m.
- An early call while project compilation was incomplete failed with missing modules. A second attempt showed that material compilation requires a renderer. Both new workers use offscreen rendering. The first thumbnail was background only. After warming up the mesh, a 512 × 512 UE thumbnail showed the wooden stool. Its SHA-256 was `a308797223125f97fac345deb7ed0ce14ae2ffae6e2a094b8cd6429b7bb430cf`. Local evidence includes the image and source bundle under `dist/evidence/0.2.0.dev18/modeling/`.
- Edge ran Three.js r187 [GLTFExporter](https://threejs.org/docs/pages/GLTFExporter.html) through a loopback-only fixture. The browser exported a 1024-triangle ring with embedded color, normal and metallic-roughness maps. Blender 5.3.0 and pipeline.py converted it to FBX and three 64 × 64 PNGs. The bound UE import returned 1024 triangles and five saved packages. No online editor account was needed.
- The neutral project passed tests/ue59_project_capabilities.py with published index refresh, project and engine definition lookups, clangd zero errors, 106 native toolsets, editor viewport and gameplay capture. The skill upgrade is independent of runtime upgrade. Updating only the runtime initially failed the installed skill inventory check. Apply the matching unreal-skills and asset-reimport capabilities as appropriate.
- Blender 5.3.0 portable Windows x64 matched the [official archive](https://download.blender.org/release/Blender5.3/) SHA-256 `3ac567a63d59d9934f7b9213bfb27ba05760e1fb366f8f55c381573ec3eabfa8` and Windows reported a valid executable signature. The separate profile loaded the official 1.0.0 add-on. The 1.0.2 server exposed 26 tools via the WorkBuddy stdio entry. The SDK retrieved scene objects and Blender version in a disposable background session. The [official security warning](https://www.blender.org/lab/mcp-server/) applies to this code-capable endpoint. This is separate from WorkBuddy desktop UI acceptance.

## Candidate and client verification

Independent builds reproduced runtime SHA-256 `76cb4042305b7ec03607830bc2915d686e4e747387f1e8d0ab81fb30bd8f3c66` and init SHA-256 `d25390fa4b293e8c5f04c510200bd899beefbf5ace098b542d040be3ef9bbbb0`. The extracted candidate upgraded the isolated runtime and creator skills. The local fixture at Git revision `4f29e02` passed independent verify-project with status ready, including build, editor MCP and PIE. Environment, history, asset helper upgrade from dev17, package update and rollback, runtime transaction, workflow schema, saved-asset host and skill inventory tests passed. A Windows clone initially changed Python file line endings. Marking the model scripts as byte-preserved fixed the clone and rollback regression.

WorkBuddy 5.11.3.0 received the five modeling skill files, byte-identical to the candidate and installed project. The project skill installer test passed. The Windows desktop was locked during the native discovery attempt, so neither desktop discovery nor an in-app model call is claimed. The four public client layouts were separately rebuilt and tested with their released dev17 pin. They were not repinned to this development candidate.

## Remote Windows acceptance

The separate Windows QA host started without Blender. The reconstructed dev18 init ZIP matched the full digest above. Both provision-project and independent verify-project reported ready with nine passed checks. The verification PIE run was `7e5affad7f8d41c79bc047c3ee553be0`. The remote installer used the verified 5.3.0 portable ZIP and pinned Blender Lab checkout, enabled the add-on in its own profile and added the blender-lab connector. The five project skill files matched the candidate. An independent stdio client exercised get_objects_summary and execute_blender_code. WorkBuddy desktop acceptance is tracked separately.

The maintenance client saved a single-material vase as BLEND and GLB with one UV layer. The 816 quads became 1632 triangles. The first GLB used a blue base color factor. Its converted PNG started at RGB (44, 121, 215). A second GLB carried an embedded blue map. Bound import `37a0323511ec432e9dc8aa561749270f` created a mesh, a material and three maps. Bound export `1023e03d85d0452b9b6e9b1752f0ba9f` read back one assigned slot and all three textures. The exported 16 × 16 base color TGA started at RGB (6, 48, 173). Both early thumbnails appeared gray, including one captured 45 seconds after warmup. The second full PNG digest was `79e9a550b163a0e41795ae0d33ac6f56226fdbb12d1bb25682b0add7cf5129f8`. The returned 220 px JPEG was checked against SHA-256 `d8ffc7ec05beb94b36bf6898c50da7e42fe2c1eb63993a2dbf8dc4fd713f2fa3`.

The maintenance client's third fixture, `/Game/Art/BlueGoldVase/SM_BlueGoldVase`, used 256 × 256 maps with contrasting stripes. Two initial previews appeared gray. In a single verified editor session, the fifth successive render showed a blue vase with gold stripes. The full PNG SHA-256 was `276c7989c22d11b64005056fdc4565190f65223860b31226cd52a32dcf0c0474`. The returned 220 px JPEG matched `c709983ed3f0d0272b4391522c5d285440344ac73155a451382f9a9f81787cf2` and was inspected locally. After loading the asset, material.get_summary resolved the short material name. Three texture samples fed BaseColor, Normal and ORM. The latter's RGB outputs fed AmbientOcclusion, Roughness and Metallic respectively. The visual pass applies to this striped fixture only.

### WorkBuddy desktop

On the remote host, WorkBuddy 5.12.3 used Hy4 flash in the same isolated project. The first task read the project skill and used a local stdio client after reporting that it could not find the Blender tools. It corrected a failed UV write and a black texture, saved WBBandedJar and ran the project pipeline. Five packages were observed in `/Game/Art/WBBandedJar`. This establishes a WorkBuddy-driven fallback path.

The connector manager showed blender-lab online with all 26 tools enabled. A fresh task in the same workspace displayed native calls to get_objects_summary and execute_blender_code. The first returned the default scene. The second opened the earlier BLEND and reported a single mesh with UVs, one material and a packed texture. No additional paid 3D requests were made.

The new task made WBBandedJarNative as an independent copy and reopened the saved BLEND. Its GLB contained a single opaque material, UV0, and a 512 × 1024 embedded PNG that matched the original stripe image byte for byte. The GLB SHA-256 was `950e5aac9b0665e810523892d3f670dc7fc53fb14820550b159fb13d1aba605c`. The source supplied BaseColor only. Normal and ORM used the preparation defaults. This is a texture-preservation and binding test, not a test of detailed normal or roughness generation.

WorkBuddy recovered from a system Python 3.13 dependency mismatch using project Python 3.11. The manifest digest was `ab72690effcd537520867a2a889a11f2f8bff020556807b92959700a84b16fdc`. Import `5dc47e9d7c4e461d91f88b9abb9ac126` went from planned to passed. The mesh measured 0.224 × 0.224 × 0.32 m with 3024 triangles. The five packages were saved under `/Game/Art/WBBandedJarNative`. The client report is at `Art/WBBandedJarNative/REPORT.md` in the remote fixture.

The maintenance client separately inspected the opaque material and three connected samples through the project's UEEditor MCP and captured five previews in one editor session. The orange and blue bands were visible. The original PNG SHA-256 was `265f31979c5e62f7d10eaa23495c566f03d7256ab231e97ae954d5807e7d786d`. The returned 220 px JPEG was inspected and matched `527a55d2625ae16a50f52b181ed60ffeb039d6f5c3397eff1e36649ef135c1af`. The editor opened for the check was closed through the bound action without force. No gameplay check was run on the jar.

Bound export `0182706235f74f1bbce6f51b9b5dc1af` read the saved mesh back with one assigned material slot, `Slot_WBBandedJarNative`. The four files existed and the FBX carried the Kaydara FBX Binary header.

| Export | Verified SHA-256 |
| --- | --- |
| FBX | `1f44cba7140cc1b6d84949fdce394aa6992ec057129703615a5f696703899cf7` |
| BaseColor TGA | `d80aa1ff9dc8bc797ef791e99348d9821fa46a3277ddd3a3f1f8203aa9114d0e` |
| Normal TGA | `644ed4f6a2760faae646b68563eec44a8471b8103638a7d13c19cfb54b19ac70` |
| ORM TGA | `3edfa86e9062a8c4cc81c429712e535a431629b0954a9962d0f82a34e5fe333c` |

### Follow-up skill instructions

The separate `unreal-model-generation-0.2.0.dev18-field1.zip` has SHA-256 `d8219246c950ffa53b544a0b45b1769ddce464e0ea2e1a3864a4e64ab099078b`. Only SKILL.md changed from the tested five-file skill. All four scripts matched byte for byte. The original candidate ZIP was preserved. Quick validation, the offline model generation contract and the inventory audit on a separate build passed. The post-test guidance covers project Python selection, new WorkBuddy tasks, packed images and repeated preview checks. The five-frame acceptance harness was separately checked with a mock session.

## Reproduction

Run tests/model_generation.py offline. Run tests/blender_lab_mcp.py with the isolated server Python after configuring WorkBuddy. For the browser fixture copy tests/web_model_export.mjs to a new directory with three and playwright-core installed, then run it in Node on Windows with Edge. Use the skill's pipeline command on web.glb. For a fresh asset bundle, run tests/assetcustoms_mcp.py with --project, --manifest, a new --output and --preview. Inspect preview.png visually. The export-only flag supports a second readback without another import. Keep all paid jobs and signed URLs out of CI.
