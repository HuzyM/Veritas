const fs=require('node:fs'),path=require('node:path');
const read=f=>fs.readFileSync(path.join(__dirname,f),'utf8').replaceAll('\r\n','\n');
const html=`<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Veritas · Checkout · Local demo</title>
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<style>${read('workspace.css')}</style>
<body data-ui><a id="skip" href="#main">Skip to main content</a><div id="shell"><nav id="side" aria-label="Workspace"></nav><div id="shade" data-act="close"></div>
<div id="workspace"><div id="top"></div><div id="middle"><main id="main" tabindex="-1"><div id="content"></div></main><aside id="inspector"></aside></div></div></div>
<dialog id="modal" aria-labelledby="heading"></dialog><div id="hint" role="tooltip" hidden></div><div id="notice" role="status"></div>
<script>${read('resize.js')}\n${read('trace.js')}\n${read('workspace.js')}</script></body></html>`;
fs.writeFileSync(path.join(__dirname,'Veritas-Workspace.html'),html);
