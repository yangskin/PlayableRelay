# PlayableRelay public installer. Windows PowerShell 5.1. SPDX-License-Identifier: MIT
[CmdletBinding()]
param(
    [ValidateSet('Deploy','Plan','Verify','Install')][string]$Mode = 'Deploy',
    [ValidateSet('WindowsAgent','Codex','ClaudeCode','Copilot')][string]$Client = 'WindowsAgent',
    [string]$ProjectDirectory = (Join-Path $env:USERPROFILE 'Unreal Projects\MyFirstUE'),
    [string]$SddSpace,
    [string]$EngineRoot,
    [ValidateSet('force','serial')][string]$BuildMode,
    [string]$Archive,
    [string]$SkillsRoot
)
$ErrorActionPreference = 'Stop'
# Agent processes can pass a PowerShell 7 module path to Windows PowerShell 5.1.
$nativeModules = Join-Path $PSHOME 'Modules'
if ($nativeModules -notin ($env:PSModulePath -split ';')) {
    $env:PSModulePath = $nativeModules + ';' + $env:PSModulePath
}
$digest = '948d20df77f330a15d94c9a08b08bb8e6ae99712d284b2e84e66d116a62cfab0'
$url = 'https://github.com/yangskin/PlayableRelay/releases/download/clients-v1.0.45/playablerelay-client-catalog-1.0.45.zip'
$stage = $null
$code = 'INSTALL_FAILED'
$recovery = 'Check directory access and retry with the same project path.'
function Get-InstallerDigest([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '').ToLowerInvariant() }
    finally { $sha.Dispose(); $stream.Dispose() }
}
function Test-InstallerTree([string]$Directory, $Hashes) {
    $items=@(Get-ChildItem -LiteralPath $Directory -Recurse -Force)
    if (@($items | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) { return $false }
    $files=@($items | Where-Object { !$_.PSIsContainer })
    $folders=@($items | Where-Object PSIsContainer)
    $expectedFolders = @($Hashes.Keys | Where-Object { $_ -match '/' } | ForEach-Object { $_.Split('/')[0] } | Sort-Object -Unique)
    if ($files.Count -ne $Hashes.Count -or $folders.Count -ne $expectedFolders.Count) { return $false }
    foreach ($file in $files) {
        $relative=$file.FullName.Substring($Directory.Length + 1).Replace('\','/')
        if (!$Hashes.ContainsKey($relative) -or (Get-InstallerDigest $file.FullName) -cne $Hashes[$relative]) { return $false }
    }
    return $true
}
try {
    if (!$SkillsRoot) {
        $SkillsRoot = switch ($Client) {
            Codex { Join-Path $env:USERPROFILE '.agents/skills' }
            ClaudeCode { Join-Path $env:USERPROFILE '.claude/skills' }
            Copilot { Join-Path $env:USERPROFILE '.copilot/skills' }
            WindowsAgent { Join-Path $env:LOCALAPPDATA 'PlayableRelay/client-skills/1.0.45' }
        }
    }
    $root = [IO.Directory]::CreateDirectory($SkillsRoot).FullName
    $destination = Join-Path $root 'playablerelay-start'
    $entry = Join-Path $destination 'scripts/start-project.ps1'
    $stage = Join-Path $root ('.relay-install-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($stage)
    if (!$Archive) {
        $code = 'DOWNLOAD_FAILED'
        $recovery = "Retry the public release URL or provide its downloaded ZIP with -Archive: $url"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $Archive = Join-Path $stage 'client.zip'
        $web = New-Object Net.WebClient
        try { $web.DownloadFile($url, $Archive) } finally { $web.Dispose() }
    } else {
        $localArchive = (Get-Item -LiteralPath $Archive).FullName
        $Archive = Join-Path $stage 'client.zip'
        [IO.File]::Copy($localArchive, $Archive)
    }
    $code = 'HASH_MISMATCH'
    $recovery = "Obtain the original client ZIP from $url and retry."
    if ((Get-InstallerDigest $Archive) -cne $digest) {
        throw 'Client ZIP does not match the published SHA-256.'
    }
    $code = 'INSTALL_FAILED'
    $recovery = 'Check the skill directory permissions and retry.'
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $unpacked = Join-Path $stage 'catalog'
    [IO.Compression.ZipFile]::ExtractToDirectory($Archive, $unpacked)
    $source = Join-Path $unpacked 'plugins/playablerelay/skills/playablerelay-start'
    $installStatus = 'installed'
    $mutex = [Threading.Mutex]::new($false,'Local\PlayableRelay-ClientInstallation')
    try { $owned=$mutex.WaitOne(30000) } catch [Threading.AbandonedMutexException] { $owned=$true }
    if (!$owned) { throw 'Another client installation is active. Retry this command.' }
    try { [IO.Directory]::Move($source, $destination) } catch [IO.IOException] {
        if (!(Test-Path -LiteralPath $destination)) { throw }
        $code = 'SKILL_CONFLICT'
        $recovery = 'Preserve the existing skill. Use a separate -SkillsRoot or reconcile it before retrying.'
        $existing = Get-Item -LiteralPath $destination -Force
        if (!$existing.PSIsContainer -or ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Existing skill location is not an ordinary directory.'
        }
        $current=@{}
        foreach ($file in (Get-ChildItem -LiteralPath $source -File -Recurse -Force)) {
            $current[$file.FullName.Substring($source.Length+1).Replace('\','/')]=Get-InstallerDigest $file.FullName
        }
        if (Test-InstallerTree $destination $current) { $installStatus='reused' }
        else {
            # Exact file set and digests from the published 1.0.2 catalog.
            $previous=@{
                'SKILL.md'='8e09bc852a21008f8d2528734463bc685f6edee20cfa54d40a40e8878b134093'
                'assets/playablerelay-init-0.2.0.dev16.zip'='1ded15bc046bcb0c50c7428ef15738e71cc5fd407bf0b8e5eaea3d230062d2d3'
                'release.json'='e10689c7a0cd86ff998a26c50a231283a3a27eacb12e5048994384d7f0ddaf94'
                'scripts/acquire.ps1'='7a4125cc587324d1ddc2581932f65b4aa2c72e33c7b6a0d33f0df616f676e0e1'
                'scripts/start-project.ps1'='8fcdfd3b8db8fe932011dd99c38d9fc8254d554b66726aaef6a431c2c0d1a18b'
            }
            $previous103=$previous.Clone()
            $previous103['SKILL.md']='08560878651beff189c74f288c7fc9f304e872c91aa8c82d44945feae1ba54ec'
            $previous103['scripts/start-project.ps1']='d6303d6224fa106ca40306ba3a91cdb20a1a594d6c7ce326ef991e12c18e8201'
            $previous103['scripts/git-service.ps1']='7de2b89192c75b9773738f5ec999c8f2f1169d2001fc7ead44583eed92d8d956'
            $previous104=$previous103.Clone()
            $previous104['SKILL.md']='fb07c134ce9be8351d8369dd984784748c411a615795623272503b253d74aaf0'
            $previous104['scripts/start-project.ps1']='8746cf0906daa16fff89add3b19c6a77c682d09c29e4191e0c187abc878db6d3'
            $previous104['scripts/git-service.ps1']='95c2e7e3762e5dc31526da07a13a5d641a767629c8674eeb7bad8785b6df83cc'
            $previous104['scripts/git-transfer.ps1']='84af1de044b9fdb518176f8ee1d4751d5a8858bef9289055544dec4a68df59a2'
            $previous105=$previous104.Clone()
            $previous105.Remove('assets/playablerelay-init-0.2.0.dev16.zip')
            $previous105['SKILL.md']='f8558cd2564b04f20a6e5a53039a0d6f6a78a5951aa26ce6ba2f3fe1eedbffdf'
            $previous105['assets/playablerelay-init-0.2.0.dev17.zip']='a3672ebe3d159d9e1bcc87d380d1265bd624d9af6c3ebb013a240f028de29062'
            $previous105['release.json']='887f7a665e72e6c6eeb5c7bf5f0fce3a09a6536f3c0e0b45722c6bb9860c6d45'
            $previous109=@{
                'LICENSE'='a8dba232d7316d3f2995ae1be24bc5cb5128e39914f76a1a9bc491ccc601efc6'
                'SKILL.md'='ffd2b83ec373c45c3712fea3bfc994ddd3033785900fead902fa82b8fd0637eb'
                'agents/openai.yaml'='4ebeab1ceb654c4cfb7f9aa9c7da8790f4d7857c0005dff21935a0d41051009c'
                'assets/playablerelay-init-0.2.0.dev18.zip'='2cff165715e35d31bfb58aaad9514a84570d16b3c46f1af4da5aa8a6746fc7e0'
                'release.json'='c30f614ae23a32a7575733ed202a5524db3fd753964dca3c0f39b1339e1077fc'
                'scripts/acquire.ps1'='7a4125cc587324d1ddc2581932f65b4aa2c72e33c7b6a0d33f0df616f676e0e1'
                'scripts/git-service.ps1'='95c2e7e3762e5dc31526da07a13a5d641a767629c8674eeb7bad8785b6df83cc'
                'scripts/git-transfer.ps1'='84af1de044b9fdb518176f8ee1d4751d5a8858bef9289055544dec4a68df59a2'
                'scripts/start-project.ps1'='8746cf0906daa16fff89add3b19c6a77c682d09c29e4191e0c187abc878db6d3'
            }
            $previous112=@{
                'LICENSE'='a8dba232d7316d3f2995ae1be24bc5cb5128e39914f76a1a9bc491ccc601efc6'
                'SKILL.md'='5a30e1e79689671df24a8fa3e96f115eb88a2fde8d579e09f3ad0bc69902ffa1'
                'agents/openai.yaml'='4ebeab1ceb654c4cfb7f9aa9c7da8790f4d7857c0005dff21935a0d41051009c'
                'assets/playablerelay-init-0.2.0.dev19.zip'='ed150bc6f8268454da8c136d8f0cf94b7add3e8010efd236efb90bd61e6f659a'
                'release.json'='8e7c968260e49fb3c9ffad3a0cc8ef6d810a86500501f7754cb5446a4601b1b1'
                'scripts/acquire.ps1'='7a4125cc587324d1ddc2581932f65b4aa2c72e33c7b6a0d33f0df616f676e0e1'
                'scripts/git-service.ps1'='95c2e7e3762e5dc31526da07a13a5d641a767629c8674eeb7bad8785b6df83cc'
                'scripts/git-transfer.ps1'='84af1de044b9fdb518176f8ee1d4751d5a8858bef9289055544dec4a68df59a2'
                'scripts/start-project.ps1'='8746cf0906daa16fff89add3b19c6a77c682d09c29e4191e0c187abc878db6d3'
            }
            $previous113=$previous112.Clone()
            $previous113.Remove('assets/playablerelay-init-0.2.0.dev19.zip')
            $previous113['SKILL.md']='9c14f722ada6b4fbcdec0e4460f73223f4855aea095d21854155a79cf08709ee'
            $previous113['assets/playablerelay-init-0.2.0.dev20.zip']='ac0fd2b15f97c85821155335ce687a362a2c0eda40a09baf574f84f041a545b9'
            $previous113['release.json']='7e19ced1c7e66673f878a3a16b0581e4e77febdd0ad706431541f2962568cca1'
            $previous114=$previous113.Clone()
            $previous114.Remove('assets/playablerelay-init-0.2.0.dev20.zip')
            $previous114['assets/playablerelay-init-0.2.0.dev21.zip']='def428f049454ccee25476e5618074c2929d7d628603c67ce05259f17a765aad'
            $previous114['release.json']='e49180135af95890831a5b072c9859cf879360f97b81ce8d611d245f8820664c'
            $previous115=$previous114.Clone()
            $previous115.Remove('assets/playablerelay-init-0.2.0.dev21.zip')
            $previous115['SKILL.md']='9c14f722ada6b4fbcdec0e4460f73223f4855aea095d21854155a79cf08709ee'
            $previous115['assets/playablerelay-init-0.2.0.dev22.zip']='578fdb65722af7f51e004c2c933084787e9d5df3457168d643bb45057f84a3d6'
            $previous115['release.json']='cc3063f6dba2155de46540401dd88511ae8c3f89c62675e556c5493229d8b14c'
            $previous116=$previous115.Clone()
            $previous116.Remove('assets/playablerelay-init-0.2.0.dev22.zip')
            $previous116['assets/playablerelay-init-0.2.0.dev23.zip']='2052dba7c2c5ded56cac4fd2bfc9394b73852525ba4ddbd49c6ac5fd5c8ee258'
            $previous116['release.json']='9b2207feeae553da8dbdd292683460769bac1efb01ea1896bfa048d73275563a'
            $previous117=$previous116.Clone()
            $previous117.Remove('assets/playablerelay-init-0.2.0.dev23.zip')
            $previous117['assets/playablerelay-init-0.2.0.dev24.zip']='adf3998e464fb704082385a9f2b39ecb6e691b40d96c80b8523afee2595b3aa5'
            $previous117['release.json']='65e09172fe3c6df8fdf6e63a9af8e34f1a552ac3950d6e6df33973dc78914746'
            $previous118=$previous117.Clone()
            $previous118.Remove('assets/playablerelay-init-0.2.0.dev24.zip')
            $previous118['assets/playablerelay-init-0.2.0.dev25.zip']='74a93572d46727eb6b69bdddb7e15e8a17368c63acf69e4e0c8830a8c864b12a'
            $previous118['release.json']='45af8c54157749b862f003b69592b01a4c5993b67757f03baa23997a36acf8e3'
            $previous118['scripts/acquire.ps1']='9bd52913abfb201ccc0de3bb7108178b13b89ed807cf786e4a59eeecc897155f'
            $previous118['scripts/fetch-release.ps1']='727e7c557db8c2bbe37c69a6eef2732e13ebdbe686957d06d2be47f06b1dde3b'
            $previous119=$previous118.Clone()
            $previous119.Remove('assets/playablerelay-init-0.2.0.dev25.zip')
            $previous119['assets/playablerelay-init-0.2.0.dev27.zip']='c0b80d7a190283d00d3275a726a59123b5a0617041c5b2bdbf8c4aedecf338d2'
            $previous119['release.json']='d1aa8f0700707ff6fd4e61974df5a3d19dd23e7a1e1439aef35c2ba6a5ede5f1'
            $previous119['SKILL.md']='ce535d48ca1ae717dd8e7a8ce1f3a5271df0712616211750d91300cde5413f3e'
            $previous119['agents/openai.yaml']='fc0c0158083a8bf12d243b4127ac0990092327b37d0cf8a93cad2ca20ce7143c'
            $previous120=$previous119.Clone()
            $previous120.Remove('assets/playablerelay-init-0.2.0.dev27.zip')
            $previous120['assets/playablerelay-init-0.2.0.dev28.zip']='263c7cf5cd8b0ac0721b24be11ed108b6a27213f1735ad2bc4053bf5cb08ddb7'
            $previous120['release.json']='1ac0cfcd4af807da60496e15ae614346cfc4ac2b661b2787b08f758f91f5a1cf'
            $previous120['SKILL.md']='72a478784e11043f9642311fc5ac5358686e477e9abf7f12acb7f50a9897ca1f'
            $previous121=$previous120.Clone()
            $previous121.Remove('assets/playablerelay-init-0.2.0.dev28.zip')
            $previous121['assets/playablerelay-init-0.2.0.dev29.zip']='22ed54cb2b2da9bcab2c59e169c6f5b4c283671cbda22cbd1dce67f458a26be9'
            $previous121['release.json']='77fb9023b7fc70a179606ee1d9ec99ed73c43b0d1969b0af1d91f8ef7c0ff901'
            $previous121['SKILL.md']='5c5bb41de151d03fb7b6bb0c46a6258e16e57a200ab695140084ba0c4ed10870'
            $previous127=$previous121.Clone()
            $previous127.Remove('assets/playablerelay-init-0.2.0.dev29.zip')
            $previous127['assets/playablerelay-init-0.2.0.dev35.zip']='6d6585469c605fabc2116f71def83a02c26f0cae9bab0e3e9cd8c3cbba2d15a3'
            $previous127['release.json']='e7f62048ffc8fe124a5f270a315e2f887b9199c89430f1fa46e24c32c5e47028'
            $previous127['SKILL.md']='edd538a10b0426473502e8ef3361b463e6619886761caeaffeb97b912ff20b87'
            $previous128=$previous127.Clone()
            $previous128.Remove('assets/playablerelay-init-0.2.0.dev35.zip')
            $previous128['assets/playablerelay-init-0.2.0.dev36.zip']='e4ecbadc25fd1ea311aa2762d27c0addefa91eab501ce6a752ee68264bca9c4b'
            $previous128['release.json']='2831af499f44110a60f6932a45a9b798dbbd4b1f0c1af61b76081486839e6057'
            $previous128['SKILL.md']='d3524bb37dd50d3e62df0baca18763727758880f3607b0012f3ffe698e8ea1af'
            $previous129=$previous128.Clone()
            $previous129.Remove('assets/playablerelay-init-0.2.0.dev36.zip')
            $previous129['assets/playablerelay-init-0.2.0.dev37.zip']='71f5e735ee152da3f140a7c13ebdb2582518d3d294e715729e38845b55f595ed'
            $previous129['release.json']='569cb33617aae567e93c9edbd9213157345decc628afa2f5581d1811900bb9ab'
            $previous129['SKILL.md']='34cb3f8d1025245d329452542a7bc5e59f546de41108e759773dedb2730f8c87'
            $previous130=$previous129.Clone()
            $previous130.Remove('assets/playablerelay-init-0.2.0.dev37.zip')
            $previous130['assets/playablerelay-init-0.2.0.dev38.zip']='333de727b1caa21775861922bd6bea0553932ed94fa1739fcaf73555c513dfff'
            $previous130['release.json']='44cefe7af102f45b12ab6b15c5cc802876c56a0c358f6e31cf4bbd3fa940a243'
            $previous130['SKILL.md']='709b8445d4fd4ecc12685bf476cacbec4137174d1796bd8cd3dc8c09325251d4'
            $previous130['references/legacy-sync.md']='20c630085e44ed6cd44c740f883aab1ad47060e6a0792473a169d3bdd319957f'
            $known=$false
            $previous131=$previous130.Clone()
            $previous131.Remove('assets/playablerelay-init-0.2.0.dev38.zip')
            $previous131['assets/playablerelay-init-0.2.0.dev39.zip']='4a4dc2669460c144a8e7e7d1dd85962f7edbdb1d7577f4324ff1f136ee5b61df'
            $previous131['release.json']='cc97bc91626425d3bfa133d42caa93094bc35eaff581b76b61201626e9161302'
            $previous131['SKILL.md']='ea82ba421c9144851a62b541c034b834e7c899ee80f1090bf3dbfc15cffdfb98'
            $previous133=$previous131.Clone()
            $previous133.Remove('assets/playablerelay-init-0.2.0.dev39.zip')
            $previous133['assets/playablerelay-init-0.2.0.dev41.zip']='ab7ce6371647e1409c0c061eab73afdba740295686096f8c4e55d2a723d70b3d'
            $previous133['release.json']='2f2eaa68b4d43867b8cf63fe3d1dffb593d52dee077e1543db69a181b45e2326'
            $previous133['SKILL.md']='9b362d0322b7e701a00e024ac53dceafe900b8dd6b1fec06f9a09db79cc4ecde'
            $previous134=$previous133.Clone()
            $previous134.Remove('assets/playablerelay-init-0.2.0.dev41.zip')
            $previous134['assets/playablerelay-init-0.2.0.dev42.zip']='309b0c1b62cee2743c5caf688679cf1e10fa464b275a9ff9791862e42638c85d'
            $previous134['release.json']='d53105687915a6e5abb43a1d0b58774fc6b2093bb02f29d9395956cb3671ae54'
            $previous134['SKILL.md']='1d899f827c36e97839d81389a02e6c3c0ed7ba164457aaeb51ed636321b1b6d2'
            $previous135=$previous134.Clone()
            $previous135.Remove('assets/playablerelay-init-0.2.0.dev42.zip')
            $previous135['assets/playablerelay-init-0.2.0.dev43.zip']='2c7e18f9063fb06a3a8b21f0eabe128e4e1ad371063151e6301b5e28f290db2f'
            $previous135['release.json']='51554ee45e7853c9b009648ea4fac0374bd5a2726c1eceb7679b231fc1f6d165'
            $previous135['SKILL.md']='ed34bd00179614d72bf50ebc90b4127b24e5cfff749dd26b61606fe7cada1ffe'
            $previous135['scripts/start-project.ps1']='2b36d2bbdbbd7ea32148fcea301b6d996718d3cd768a132d22fb9c4f89f0f86f'
            $previous136=$previous135.Clone()
            $previous136.Remove('assets/playablerelay-init-0.2.0.dev43.zip')
            $previous136['assets/playablerelay-init-0.2.0.dev44.zip']='1e9935559ec706cde421615b64091ab1f4e9d847eb59a1034e25f9cef974e723'
            $previous136['release.json']='2b8593d2a65c24affb84232c43ca843649184f90cd955b4227af303a68142b59'
            $previous136['SKILL.md']='2178a2d5929462cd7fa1db3532a7142220e8df7a55b24a87e4fed5c6266bfe03'
            $previous137=$previous136.Clone()
            $previous137.Remove('assets/playablerelay-init-0.2.0.dev44.zip')
            $previous137['assets/playablerelay-init-0.2.0.dev45.zip']='990b78988c07425a9974bd510dc3564b9bce5fd7cad2c99ebd9c3bd71083ec4d'
            $previous137['release.json']='6b717e0adb906f57bd87e05f6903970351691ea816f35d24499abc3cf2ab5c9d'
            $previous137['SKILL.md']='35668e507c4c6c8c9a497997ac528b2c5a0841d4a81918fcc5bb9e7e1c96b82b'
            $previous137['scripts/start-project.ps1']='f0e68b836084d6a49cccdc712447b51f377a59fb6b15d0297c704b93be47ac17'
            $previous138=$previous137.Clone()
            $previous138.Remove('assets/playablerelay-init-0.2.0.dev45.zip')
            $previous138['assets/playablerelay-init-0.2.0.dev46.zip']='635663a5283c010f44d5b5d2e592b4bd9847c038b4f6d7205168d078825cba15'
            $previous138['release.json']='243060f8ce91b6aa5c509b74a286c63beb3052bb30aaee12b11f60be61c14f32'
            $previous138['SKILL.md']='82b5d82a39f2b9926acc2d660fbb54348074228a3a7fe9eed8078f251db0c743'
            # Exact published catalogs for the last three Windows clients.
            $previous139=@{
                'LICENSE'='a8dba232d7316d3f2995ae1be24bc5cb5128e39914f76a1a9bc491ccc601efc6'
                'SKILL.md'='15bb511625c4e06ca34effc531adc5bbb22f6960bde91b5e68d8b27530897feb'
                'agents/openai.yaml'='fc0c0158083a8bf12d243b4127ac0990092327b37d0cf8a93cad2ca20ce7143c'
                'assets/playablerelay-init-0.2.0.dev47.zip'='829568a736d12219eaca16f337eb3da5d13b94be27b7cebbd3b6e2b7178ec2c6'
                'references/legacy-sync.md'='20c630085e44ed6cd44c740f883aab1ad47060e6a0792473a169d3bdd319957f'
                'release.json'='fb2d285bb5cb737d7d47a98af13ee7144ac6dd7c019088f7bab3601ac2f0a061'
                'scripts/acquire.ps1'='9bd52913abfb201ccc0de3bb7108178b13b89ed807cf786e4a59eeecc897155f'
                'scripts/fetch-release.ps1'='727e7c557db8c2bbe37c69a6eef2732e13ebdbe686957d06d2be47f06b1dde3b'
                'scripts/git-service.ps1'='95c2e7e3762e5dc31526da07a13a5d641a767629c8674eeb7bad8785b6df83cc'
                'scripts/git-transfer.ps1'='84af1de044b9fdb518176f8ee1d4751d5a8858bef9289055544dec4a68df59a2'
                'scripts/start-project.ps1'='f0e68b836084d6a49cccdc712447b51f377a59fb6b15d0297c704b93be47ac17'
            }
            $previous140=$previous139.Clone()
            $previous140.Remove('assets/playablerelay-init-0.2.0.dev47.zip')
            $previous140['SKILL.md']='1f0e4ed49cf0643cb2c0c514246dafde5db92c881dd8ec5c38244eb727ab0549'
            $previous140['assets/playablerelay-init-0.2.0.dev48.zip']='c5c25b641d0a88f8da0fdc93e8348c462a2c4214d498d6a4d2045974f06e4754'
            $previous140['release.json']='70f5ee3a43d937ea2451c28dd087bedeece3f71a4442382c804bfb80a09a8356'
            $previous141=$previous140.Clone()
            $previous141.Remove('assets/playablerelay-init-0.2.0.dev48.zip')
            $previous141['SKILL.md']='023f318f5702089a6e7726d3f09bebf19ff29e5e604b220a1f9de9c873c521a3'
            $previous141['assets/playablerelay-init-0.2.0.dev49.zip']='2c1037cde483eac10120c0195db3d0d2ebac4413983c5154c3af2b9037912547'
            $previous141['release.json']='1d01b2e9962f2959014ab8749123a8a2d81f396b5c18a345b5bf5349feff6c72'
            foreach ($tree in @($previous141,$previous140,$previous139,$previous138,$previous137,$previous136,$previous135,$previous134,$previous133,$previous131,$previous130,$previous129,$previous128,$previous127,$previous121,$previous120,$previous119,$previous118,$previous117,$previous116,$previous115,$previous114,$previous113,
                               $previous112,$previous109,$previous105,$previous104,$previous103,$previous)) {
                if (Test-InstallerTree $destination $tree) { $known=$true; break }
            }
            if (!$known) {
                throw 'Existing skill differs from the released versions.'
            }
            $backup=Join-Path $stage 'previous'
            [IO.Directory]::Move($destination,$backup)
            try { [IO.Directory]::Move($source,$destination) }
            catch {
                try { [IO.Directory]::Move($backup,$destination) }
                catch { $stage=$null; throw "Previous skill preserved at $backup. Restore it to $destination." }
                throw
            }
            $installStatus='upgraded'
        }
    }
    $mutex.ReleaseMutex()
    $owned=$false
    $skill = Join-Path $destination 'SKILL.md'
    if ($Mode -eq 'Install') {
        [ordered]@{status=$installStatus;version='1.0.45';skillPath=$skill;sha256=$digest} | ConvertTo-Json
        exit 0
    }
    $code = 'DEPLOYMENT_FAILED'
    $recovery = 'Inspect the returned stage and its log. Resume with the same project and SDD paths.'
    $actions = switch ($Mode) {
        Plan { 'plan-project' }
        Verify { 'verify-project' }
        Deploy { 'plan-project'; 'provision-project'; 'verify-project' }
    }
    $logs = Join-Path $env:LOCALAPPDATA ('PlayableRelay/logs/onboarding-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($logs)
    $ps = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
    foreach ($action in $actions) {
        $receipt = Join-Path $logs ($action + '.json')
        $arguments = @('-Action',$action,'-ProjectDirectory',$ProjectDirectory,'-ReportPath',$receipt)
        if ($SddSpace) { $arguments += @('-SddSpace',$SddSpace) }
        elseif (!(Test-Path -LiteralPath (Join-Path $ProjectDirectory '.playablerelay/project.json'))) {
            $arguments += @('-SddSpace','Design/SDD')
        }
        if ($EngineRoot) { $arguments += @('-EngineRoot',$EngineRoot) }
        if ($BuildMode) { $arguments += @('-BuildMode',$BuildMode) }
        $output = & $ps -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $entry @arguments
        $exitCode = $LASTEXITCODE
        if (![IO.File]::Exists($receipt)) {
            if ($exitCode -ne 0 -and $output) { $output; exit $exitCode }
            throw "Missing $action receipt."
        }
        $result = [IO.File]::ReadAllText($receipt) | ConvertFrom-Json
        if ($exitCode -eq 0) {
            $expected = switch ($action) {
                'plan-project' { 'planned','provision-project' }
                'provision-project' { 'ready','verify-project' }
                'verify-project' { 'ready',$null }
            }
            if ($result.action -cne $action -or $result.status -cne $expected[0] -or $result.nextAction -cne $expected[1]) {
                throw "Unexpected outcome in $receipt."
            }
        }
        if ($exitCode -ne 0 -or $action -eq @($actions)[-1]) {
            $result | Add-Member -NotePropertyName receiptPath -NotePropertyValue $receipt
            $result | Add-Member -NotePropertyName skillPath -NotePropertyValue $skill
            $result | ConvertTo-Json -Depth 10
            exit $exitCode
        }
    }
} catch {
    [ordered]@{status='error';code=$code;message=$_.Exception.Message;recovery=$recovery} | ConvertTo-Json
    exit 1
} finally {
    if ($owned) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
    if ($stage -and [IO.Directory]::Exists($stage)) {
        $path = [IO.Path]::GetFullPath($stage)
        if ([IO.Path]::GetDirectoryName($path) -ieq $root -and
            [IO.Path]::GetFileName($path) -match '^\.relay-install-[a-f0-9]{32}$' -and
            !([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $path -Recurse -Force
        }
    }
}
