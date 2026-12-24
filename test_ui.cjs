const vm=require('node:vm'),assert=require('node:assert/strict')
const code=require('node:fs').readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]
async function test(mode){
  let requests=0, reset
  const b={}
  vm.runInNewContext(code,{document:{querySelector:()=>b},location:{hash:''},
    sessionStorage:{getItem:()=>mode==='missing'?'':'fixture'}, AbortController, clearTimeout,
    setTimeout:(fn,n)=>{ if(n===6000)reset=fn },
    fetch:async()=>{
      requests++
      if(mode==='network')throw Error()
      return {ok:mode!=='403',json:async()=>{
        if(mode==='invalid')throw Error()
        return {ok:mode==='string'?'true':mode!=='failed'}
      }}
    }})
  await Promise.all([b.onclick(),b.onclick()])
  assert.equal(requests,mode==='missing'?0:1)
  assert.equal(b.textContent, mode==='success'?'OK':'NOT')
  reset()
  assert.equal(b.textContent,'Hi')
  assert.equal(b.disabled,false)
  console.log('PASS',mode)
}
Promise.all(['success','403','network','missing','failed','string','invalid'].map(test)).catch(e=>{console.error(e);process.exitCode=1})
