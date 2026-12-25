/* 中英文切換：和作品集首頁共用同一個設定（localStorage 的 lang）。放在 <head>，避免先閃過另一種語言。 */
(function(){
  var me=document.currentScript,root=document.documentElement;
  function set(l,save){
    root.lang=l;document.title=l==='en'?me.dataset.en:me.dataset.zh;
    if(save)try{localStorage.setItem('lang',l)}catch(e){}
    document.querySelectorAll('[aria-label][data-en]').forEach(function(x){
      if(!x.dataset.zh)x.dataset.zh=x.getAttribute('aria-label');
      x.setAttribute('aria-label',l==='en'?x.dataset.en:x.dataset.zh)});
  }
  var saved=null;try{saved=localStorage.getItem('lang')}catch(e){}
  var first=saved==='en'?'en':'zh-Hant';set(first);
  document.addEventListener('DOMContentLoaded',function(){
    set(first);
    document.querySelectorAll('[data-lang]').forEach(function(b){
      b.addEventListener('click',function(){set(root.lang==='en'?'zh-Hant':'en',true)})});
  });
})();
