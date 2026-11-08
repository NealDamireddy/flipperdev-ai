"""Execute the real composer/polling JavaScript with a small DOM/fetch harness."""
from pathlib import Path
import shutil
import subprocess
import pytest


@pytest.mark.skipif(shutil.which('node') is None, reason='Node runtime required for browser JavaScript regression')
def test_polling_preserves_new_project_target_selection():
    script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element {
  constructor(){this.value='';this.children=[];this.textContent='';}
  append(...nodes){this.children.push(...nodes)}
  prepend(...nodes){this.children.unshift(...nodes)}
  replaceChildren(...nodes){this.children=nodes}
}
const elements=new Map();
const get=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id)};
const run={id:'a'.repeat(32),title:'Old Momentum project',state:'passed',build_target:{build_profile:'momentum'}};
let poll,posted;
const context=vm.createContext({console,Date,JSON,document:{getElementById:get,createElement:()=>new Element(),createTextNode:x=>x,querySelectorAll:()=>[]},setInterval:fn=>{poll=fn},fetch:async(url,options)=>{
  if(options){posted=JSON.parse(options.body);return {ok:true,json:async()=>({ok:true})}}
  return {json:async()=>url.includes('/api/run?')?{events:'',files:{},artifacts:[],logs:{}}:{token:'local',cloud:{state:'ready'},runs:[run]}};
}});
(async()=>{
 vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),context);
 await new Promise(setImmediate);
 get('runs').children[0].onclick();await new Promise(setImmediate);
 assert.equal(get('buildTarget').value,'momentum');
 get('buildTarget').value='official-1.5.1';
 await poll();await poll();
 assert.equal(get('buildTarget').value,'official-1.5.1','polling reverted user target');
 get('build').onclick();await new Promise(setImmediate);
 assert.equal(posted.build_profile,'official-1.5.1');assert.equal(posted.parent,null);
 console.log('PASS: selected Momentum -> user Official -> two polls -> new build Official');
})().catch(error=>{console.error(error);process.exitCode=1});
'''
    app = Path(__file__).resolve().parents[1] / 'src/flipperdev/studio/static/app.js'
    result = subprocess.run(['node', '-e', script, str(app)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'new build Official' in result.stdout
