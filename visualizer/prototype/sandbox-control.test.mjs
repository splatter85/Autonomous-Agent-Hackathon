import test from 'node:test';
import assert from 'node:assert/strict';
import {mountSandboxControl} from './sandbox-control.mjs';
test('unconnected sandbox control fails closed',()=>{
 const button={},status={};
 mountSandboxControl({button,status});
 assert.equal(button.disabled,true);
 assert.match(status.textContent,/not connected/);
});
