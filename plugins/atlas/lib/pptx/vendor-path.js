'use strict';
// Third-party packages live in ./vendor, not node_modules: plugin publishing leaves node_modules behind.
// pptxgenjs is vendored here; its one dependency (jszip) is shared with lib/docx/vendor.
const path = require('path');
const Module = require('module');
const dirs = [path.join(__dirname, 'vendor'), path.join(__dirname, '..', 'docx', 'vendor')];
const cur = (process.env.NODE_PATH || '').split(path.delimiter).filter(Boolean);
const add = dirs.filter((d) => !cur.includes(d));
if (add.length) {
  process.env.NODE_PATH = [...add, ...cur].join(path.delimiter);
  Module._initPaths();
}
