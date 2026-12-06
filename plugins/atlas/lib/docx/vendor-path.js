'use strict';
// Third-party packages live in ./vendor, not node_modules: plugin publishing leaves node_modules behind.
// Adding vendor to NODE_PATH lets these requires and the packages' own internal requires resolve.
const path = require('path');
const Module = require('module');
const dir = path.join(__dirname, 'vendor');
if (!(process.env.NODE_PATH || '').split(path.delimiter).includes(dir)) {
  process.env.NODE_PATH = [dir, process.env.NODE_PATH].filter(Boolean).join(path.delimiter);
  Module._initPaths();
}
