## Optional online generation

Use the creator's TokenHub account. Check [Hy3D](https://cloud.tencent.com/document/product/1823/137181), [Tripo](https://cloud.tencent.com/document/product/1823/137074) and [current billing](https://cloud.tencent.com/product/tokenhub) before a paid run. Both routes use TOKENHUB_API_KEY in the local process, or a hidden interactive prompt with --ask-key. Never put a key in chat, source control, arguments or receipts. Direct Tripo credentials and Tencent Cloud SecretId/SecretKey are separate products.

```powershell
python scripts/generate.py --model hy-3d-3.1 --faces 5000 --prompt "A wooden stool" --output D:/Art/StoolJob
```

This plans offline. After authorization for cost and any upload, add --submit once. Model choices are hy-3d-3.1, hy-3d-3.0, tripo-3d-3.1, tripo-3d-p1 and tripo-3d-p2. For a single image replace --prompt with --front HTTPS_URL or Hy3D --image LOCAL_FILE. For multiple views add --left, --right or --back HTTPS_URL to --front. Use distinct views of the same object. Hy3D needs 3000 to 1500000 faces, P1 accepts 50 to 20000 and P2 accepts 48 to 50000. Requested face counts are estimates.

With a saved job ID, use `python scripts/generate.py --resume --output D:/Art/StoolJob`. If submission is unconfirmed, inspect provider history before attempting another charge. On HTTP 402 check billing and quota. Downloaded model.glb is a source file. Inspect actual geometry, maps and dimensions before use.
