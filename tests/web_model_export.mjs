/** Run in an isolated npm directory with three and playwright-core installed. */
import { chromium } from 'playwright-core'
import { readFile, writeFile } from 'node:fs/promises'
import { resolve, sep } from 'node:path'
import { createServer } from 'node:http'

const root = resolve('node_modules/three')
const server = createServer(async (req, res) => {
  if (req.url === '/') {
    res.setHeader('Content-Type', 'text/html')
    return res.end('<script type="importmap">{"imports":{"three":"/build/three.module.js","three/addons/":"/examples/jsm/"}}</script>')
  }
  const path = resolve(root, '.' + req.url)
  if (!path.startsWith(root + sep) || !path.endsWith('.js')) return res.writeHead(404).end()
  try {
    const data = await readFile(path)
    res.setHeader('Content-Type', 'text/javascript')
    res.end(data)
  } catch { res.writeHead(404).end() }
})
await new Promise(ok => server.listen(0, '127.0.0.1', ok))
let browser
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true })
  const page = await browser.newPage()
  await page.goto('http://127.0.0.1:' + server.address().port)
  const { bytes, revision } = await page.evaluate(async () => {
    const THREE = await import('three')
    const {GLTFExporter} = await import('three/addons/exporters/GLTFExporter.js')
    function texture(color) {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 64
      const c = canvas.getContext('2d')
      c.fillStyle = color
      c.fillRect(0,0,64,64)
      return new THREE.CanvasTexture(canvas)
    }
    const map = texture('#3083cb')
    map.colorSpace = THREE.SRGBColorSpace
    const mr = texture('#ff8844')
    const mat = new THREE.MeshStandardMaterial({map,roughnessMap:mr,metalnessMap:mr,
      metalness:1,roughness:1,normalMap:texture('#8080ff')})
    const mesh = new THREE.Mesh(new THREE.TorusGeometry(.25,.07,16,32),mat)
    const glb = await new GLTFExporter().parseAsync(mesh,{binary:true,onlyVisible:true})
    return {bytes:[...new Uint8Array(glb)],revision:THREE.REVISION}
  })
  await writeFile('web.glb',Buffer.from(bytes),{flag:'wx'})
  console.log('WEB_GLB_OK',revision,bytes.length)
} finally {
  await browser?.close()
  server.close()
}
