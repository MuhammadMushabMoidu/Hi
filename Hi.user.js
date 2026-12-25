// ==UserScript==
// @name         Hi for Safari
// @namespace    MuhammadMushabMoidu/Hi
// @version      1.0.0
// @description  Check in from Hi with your current Grovex Safari session. Only acts after a tap.
// @match        https://muhammadmushabmoidu.github.io/Hi/*
// @match        https://app.grovexmarketing.com/*
// @run-at       document-end
// @inject-into  content
// @grant        GM.getValue
// @grant        GM.setValue
// ==/UserScript==

(async () => {
  'use strict'
  if (window.top !== window.self) return
  const home = 'https://muhammadmushabmoidu.github.io/Hi/'
  const site = 'https://app.grovexmarketing.com'
  const path = '/staff/attendance'
  const target = site + path
  const slot = 'hi.ticket.v1'
  const attempt = 'hi.pending.v1'
  function bounded(task) {
    let timer
    return Promise.race([task, new Promise((_,reject) => {
      timer=setTimeout(()=>reject(Error('Extension timeout')),3000)
    })]).finally(()=>clearTimeout(timer))
  }
  const read = () => bounded(GM.getValue(slot, null))
  const write = value => bounded(GM.setValue(slot, value))
  const day = () => new Date(Date.now()+19800000).toISOString().slice(0,10)
  const pause = ms => new Promise(resolve => setTimeout(resolve,ms))
  const valid = t => t && t.day === day() && Date.now() < t.until
  const text = node => (node.innerText || '').trim().replace(/\s+/g,' ')
  const shown = node => node.getClientRects().length && getComputedStyle(node).visibility !== 'hidden'

  if (location.origin !== site) {
    if (location.origin+location.pathname !== home || !['','?status=1'].includes(location.search) ||
        location.hash.includes('server=') || sessionStorage.getItem('hi.pages.v1')) return
    const b = document.querySelector('button')
    if (!b) return
    function show(ok) {
      b.disabled = true
      b.className = ok ? 'done' : 'failed'
      b.textContent = ok ? 'OK' : 'NOT'
      setTimeout(() => {b.textContent='Hi'; b.className=''; b.disabled=false},6000)
    }
    document.addEventListener('click', async event => {
      if (!event.isTrusted || !b.contains(event.target) || b.disabled) return
      event.preventDefault()
      event.stopImmediatePropagation()
      b.disabled=true
      b.textContent='…'
      try {
        const old = await read()
        if (valid(old) && old.phase !== 'done') return show(false)
        const id = crypto.randomUUID()
        sessionStorage.setItem(slot,id)
        await write({id,day:day(),until:Date.now()+120000,phase:'inspect',only:location.search==='?status=1'})
        location.assign(target+'#hi='+id)
      } catch {show(false)}
    }, true)
    const id = sessionStorage.getItem(slot)
    if (id) {
      b.disabled=true
      b.textContent='…'
      try {
        const t = await read()
        sessionStorage.removeItem(slot)
        if (valid(t) && t.id === id && t.phase === 'done') {
          await write(null)
          show(t.ok === true)
        } else show(false)
      } catch {show(false)}
    }
    window.addEventListener('pageshow', e => {if(e.persisted) location.reload()})
    return
  }

  // A random one-use ticket must exist in extension storage and in this tab.
  // Merely opening the staff portal never initiates an action.
  const incoming = new URLSearchParams(location.hash.slice(1)).get('hi')
  const id = incoming || sessionStorage.getItem(slot)
  if (!id) return
  let t
  try {t = await read()} catch {location.replace(home); return}
  if (!valid(t) || t.id !== id || t.phase === 'done') return
  if (incoming) {
    if (![path,'/login','/staff','/staff/dashboard'].includes(location.pathname.replace(/\/$/,''))) return
    sessionStorage.setItem(slot,id)
    history.replaceState(history.state,'',location.pathname+location.search)
  }
  async function finish(ok) {
    const current=await read()
    if (!current || current.id !== id || current.phase === 'done') return
    sessionStorage.removeItem(slot)
    if (ok && current.phase === 'verify') await bounded(GM.setValue(attempt,null))
    await write({id,day:day(),phase:'done',ok:ok && valid(current),until:Date.now()+30000})
    location.replace(home+(current.only?'?status=1':''))
  }
  function inspect() {
    const headings = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role="heading"],p,div,span,strong')]
      .filter(el => el.children.length < 3 && shown(el) && /^today$/i.test(text(el)))
    const inner = headings.filter(el => !headings.some(other => other!==el && el.contains(other)))
    if (inner.length !== 1) return null
    let box=inner[0].parentElement
    while (box && !box.matches('body,main,html')) {
      const s=box.innerText.trim()
      if (!/^Today\s/i.test(s) || /^\s*(Leave|Yesterday|History|Attendance history|Recent attendance)\s*$/im.test(s)) return null
      const times=s.match(/\bCame at\s+(?:0?[1-9]|1[012]):[0-5]\d\s*[AP]M\b/gi)||[]
      const buttons=[...box.querySelectorAll('button')].filter(el => shown(el) && /^check[ -]?in$/i.test(text(el)))
      if (times.length===1 && !buttons.length) return {saved:true}
      if (times.length || buttons.length) {
        if (buttons.length===1 && !buttons[0].disabled && buttons[0].getAttribute('aria-disabled')!=='true' &&
            !/Came at\s*\d|check[ -]?out|start break|end break|left at|on leave/i.test(s)) return {button:buttons[0]}
        return null
      }
      box=box.parentElement
    }
    return null
  }
  const fresh = () => location.pathname.replace(/\/$/,'')===path
  const reload = () => location.replace(target+'?hi_read='+Date.now())
  try {
    let deadline=Date.now()+12000
    let loggingIn=false
    while (valid(t)) {
      const route=location.pathname.replace(/\/$/,'')
      if (route==='/login') {
        // Leave password entry, passkeys and MFA entirely to Safari and Grovex.
        loggingIn=true
        await pause(400)
        continue
      }
      if (route==='/staff' || route==='/staff/dashboard' || (loggingIn && fresh())) {
        reload()
        return
      }
      if (!fresh() || Date.now()>deadline) return await finish(false)
      const state=inspect()
      if (!state) {await pause(250); continue}
      const current=await read()
      if (!valid(current) || current.id!==id || current.phase!==t.phase || !fresh()) return
      if (t.phase==='verify') {
        if (state.saved) return await finish(true)
        if (Date.now()+9000<deadline) {await pause(350); continue}
        return await finish(false)
      }
      if (t.phase!=='inspect') return
      if (t.only && !state.saved) return await finish(false)
      const blocked = await bounded(GM.getValue(attempt,null))===day()
      if (!state.saved && !blocked && document.visibilityState!=='visible') return await finish(false)
      t={...t,phase:'verify'}
      await write(t)
      if (!state.saved && !blocked) {
        const check=inspect()?.button
        if (!check || check!==state.button || !fresh() || !valid(t)) return await finish(false)
        await bounded(GM.setValue(attempt,day()))
        if (!valid(t) || !fresh() || check!==inspect()?.button || document.hidden) return await finish(false)
        check.click()
        const end=Date.now()+6500
        while (Date.now()<end && fresh() && !inspect()?.saved) await pause(250)
      }
      if (fresh()) reload()
      return
    }
    await finish(false)
  } catch {try{await finish(false)}catch{location.replace(home)}}
})()
