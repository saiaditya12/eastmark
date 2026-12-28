import {build} from 'esbuild'
globalThis.window={validationFile:'validation.csv'}
globalThis.matchMedia=()=>({matches:true})
globalThis.document={getElementById:()=>null}
const compiled=await build({entryPoints:['test-render.jsx'],bundle:true,platform:'node',format:'cjs',write:false,packages:'external'})
const {createRequire}=await import('node:module')
new Function('require',compiled.outputFiles[0].text)(createRequire(import.meta.url))
