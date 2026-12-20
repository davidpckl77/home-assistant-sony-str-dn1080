// Sony STR-DN1080 • Home Assistant Lovelace card • 2.0.1
(function remoteModule(){
  'use strict';
  const tag = 'sony-dn1080-remote';
  if (customElements.get(tag)) return;
  const sources = ['BD/DVD','SAT/CATV','GAME','SA-CD/CD','Bluetooth Audio','TV','VIDEO 1','VIDEO 2'];
  const modes = ['2ch Stereo','Multi Ch Stereo','Direct','A.F.D.','Dolby Surround','Neural:X','Front Surround','Audio Enhancer'];
  const levels = [
    ['frontBassLevel','Front bass'], ['frontTrebleLevel','Front treble'],
    ['surroundBassLevel','Surround bass'], ['surroundTrebleLevel','Surround treble'],
    ['frontLLevel','Front left'], ['frontRLevel','Front right'],
    ['surroundLLevel','Surround left'], ['surroundRLevel','Surround right']
  ];
  const defaults = {
    entity: 'media_player.example_receiver',
    jukebox: '',
    eq_host: '',
    tvs: [],
    lights: []
  };
  const presets = ['Movie','Music','Party','Night','Undo'];
  const ampPages={menu:'Sound field',eq:'Equalizer',levels:'Speaker levels',options:'Sound options',display:'Receiver status'};
  const icons = {
    power:'<path d="M12 2v9M6.6 5.5a9 9 0 1 0 10.8 0"/>',
    room:'<rect x="2" y="4" width="20" height="14" rx="2"/><path d="M8 21h8M12 18v3"/>',
    plus:'<path d="M4 12h16M12 4v16"/>',
    minus:'<path d="M4 12h16"/>',
    mute:'<path d="M3 9h4l5-4v14l-5-4H3zM16 9l6 6m0-6-6 6"/>',
    speaker:'<path d="M3 9h4l5-4v14l-5-4H3zM16 8q4 4 0 8M19 5q7 7 0 14"/>',
    prev:'<path fill="currentColor" d="M4 5h1v14H4zM20 5v14L10 12zM11 7v10l-7-5z" stroke-width="1"/>',
    next:'<path fill="currentColor" d="M20 5h-1v14h1zM4 5v14l10-7zM13 7v10l7-5z" stroke-width="1"/>',
    play:'<path fill="currentColor" stroke="none" d="M3 4v16l11-8zM15 5h2.5v14H15zM20 5h2.5v14H20z"/>',
    stop:'<rect x="6" y="6" width="12" height="12" fill="currentColor" stroke="none"/>',
    eq:'<path d="M4 4v4m0 5v7M12 4v10m0 4v2M20 4v2m0 4v10M1 10.5h6M9 16h6M17 8h6"/>',
    up:'<path stroke="none" fill="currentColor" d="m5 15 7-7 7 7z"/>',
    enter:'<circle cx="12" cy="12" r="1" fill="currentColor"/><path d="M12 4v4m0 8v4M4 12h4m8 0h4"/>',
    close:'<path d="m6 6 12 12M6 18 18 6"/>'
  };
  const svg = id => `<svg viewBox="0 0 24 24" aria-hidden="true" stroke="currentColor" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round">${icons[id]}</svg>`;
  const key = (op, text, label, cls='') => `<button type="button" data-op="${op}" aria-label="${label}" title="${label}" class="${cls}">${text}</button>`;
  const number = x => (typeof x==='number'||(typeof x==='string'&&/^[+-]?\d+(\.\d+)?$/.test(x)))&&Number.isFinite(+x);
  const db = x => number(x) ? `${+x > 0 ? '+' : ''}${Number(x).toFixed(1)}` : '—';
  const ok = s => typeof s?.state==='string'&&s.state.trim()!==''&&!['unavailable','unknown'].includes(s.state)&&s.attributes?.restored!==true;
  const supported = (device,flag) => {
    const mask=device?.attributes?.supported_features;
    return ok(device)&&Number.isSafeInteger(mask)&&mask>=0&&mask<=0xffffffff&&!!(mask&flag);
  };
  const transportFlags={prev:16,next:32,stop:4096};
  const canPlay=(player,cmd)=>supported(player,cmd==='play'?(player?.state==='playing'?1:16384):transportFlags[cmd]);
  const panelFields=['2CH STEREO','MULTI ST.','DIRECT','A.F.D.','DOLBY SURR','NEURAL:X','FRONT SUR.','A. ENHANCER'];
  // One byte per column, low bit at the top. Draw all lit pixels as a single path.
  const dots={
    A:'7e1111117e',B:'7f49494936',C:'3e41414122',D:'7f4141221c',E:'7f49494941',F:'7f09090901',
    G:'3e4149497a',H:'7f0808087f',I:'00417f4100',J:'2040413f01',K:'7f08142241',L:'7f40404040',
    M:'7f020c027f',N:'7f0408107f',O:'3e4141413e',P:'7f09090906',Q:'3e4151215e',R:'7f09192946',
    S:'2649494932',T:'01017f0101',U:'3f4040403f',V:'1f2040201f',W:'7f2018207f',X:'6314081463',
    Y:'0304780403',Z:'6151494543',0:'3e4141413e',1:'00427f4000',2:'6251494946',3:'2241494936',
    4:'1814127f10',5:'2745454539',6:'3e49494932',7:'0171090503',8:'3649494936',9:'264949493e',
    '/':'4020100402','-':'0808080808','.':'0000606000',':':'0036360000','+':'08083e0808',
    ' ':'0000000000','?':'0201590906',"'":'0000030000','&':'3649552250','_':'4040404040'
  };
  function writeMatrix(screen,value){
    if(screen.getAttribute('aria-label')===value)return;
    screen.setAttribute('aria-label',value);
    const chars=Array.from(value.toUpperCase());
    if(chars.length>16)chars.splice(13,chars.length-13,'.','.','.');
    let path='';
    chars.forEach((c,i)=>{
      const glyph=dots[c]||dots['?'];
      for(let x=0;x<5;x++){
        const bits=parseInt(glyph.slice(x*2,x*2+2),16);
        for(let y=0;y<7;y++)if(bits & (1<<y))path+='M'+(i*7+x)+' '+y+'h.86v.84h-.86z';
      }
    });
    const width=Math.max(1,chars.length*7-2);
    screen.setAttribute('viewBox','0 0 '+width+' 7');
    screen.querySelector('path').setAttribute('d',path);
  }
  function faceplate(){
    return `<aside id="amp" data-state="offline" aria-label="Sony STR-DN1080 front panel">
      <div class="lid" aria-hidden="true"></div>
      <div class="fascia">
        <div class="metal brand" aria-hidden="true"><span>SONY</span><i>Hi-Res<b>AUDIO</b></i></div>
        <div class="glass">
          <div class="phosphor">
            <div class="flags">
              <span id="ampOpt" title="Sound Optimizer">S.OPT</span><span id="ampEq" title="Nonzero EQ settings">EQ</span>
              <span id="ampPure">PURE DIRECT</span><span id="ampDolby">DOLBY SURR</span><span id="ampNeural">Neural:X</span>
            </div>
            <svg id="matrix" role="img" preserveAspectRatio="xMidYMid meet"><path fill="currentColor"/></svg>
            <div class="strip"><span id="ampField"></span><span class="amp-level"><span>VOL</span> <b id="ampVol"></b></span></div>
          </div>
        </div>
        <div class="switches">
          <button type="button" id="displayMode" title="Cycle the dashboard display between input, sound field and volume">DISPLAY MODE</button>
          <button type="button" id="dimmer" title="Change dashboard display brightness">DIMMER</button>
        </div>
        <div class="metal deck" aria-hidden="true">
          <div class="power-section">${svg('power')}<i></i><div class="dial"></div></div>
          <div class="ports"><span>PHONES<i></i></span><span>CALIBRATION MIC<i></i></span><span>USB<i></i></span></div>
          <div class="selector">INPUT SELECTOR<div class="dial"></div></div>
          <div class="master">MASTER VOLUME<div class="dial"></div></div>
          <div class="model-no">MULTI CHANNEL AV RECEIVER<span>STR-DN1080</span></div>
        </div>
      </div>
      <div class="feet" aria-hidden="true"></div>
    </aside>`;
  }
  const css = `
:host{display:block;position:relative;--ink:#e7e9ea;--ice:#9ee5fb;--cap:linear-gradient(#44464a,#303236 52%,#2d2f32)}
*{box-sizing:border-box}
ha-card{display:block;overflow:visible;background:none!important;box-shadow:none!important;border:0!important;padding:12px 0 24px;line-height:1.15;color:var(--ink);font:14px Arial,sans-serif}
main,button,dialog{-webkit-tap-highlight-color:transparent}
.case{position:relative;width:min(100%,272px);margin:auto;padding:19px 20px 23px;user-select:none;text-align:center;border-radius:15px 15px 24px 24px / 12px 12px 17px 17px;
background:
linear-gradient(90deg,#111214 0,#54565a 1.3%,#26272b 2%,transparent 4%,transparent 96%,#131416 98%,#393a3b 99%,#131416),
radial-gradient(ellipse at top left,#4a4c50,transparent 60%),linear-gradient(114deg,#333437,#242528 55%,#212224 85%,#2e3033);
border:1px solid #111214;box-shadow:inset 0 2px 1px #92969b99,inset 0 -4px 2px #0d0e10,0 3px 0 #131417,0 6px 6px #05070a45,0 18px 26px -10px #04050788}
.case::before{content:'';position:absolute;inset:3px 7px 5px;pointer-events:none;background-image:repeating-linear-gradient(178deg,#fff1 0,transparent 1px,transparent 3px);opacity:.19}
button{cursor:pointer;position:relative;box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:4px;min-width:0;min-height:35px;padding:0 2px;border:1px solid #161719;border-radius:4px;color:#fafafa;font:700 11px/1.08 Arial,sans-serif;text-shadow:0 1px #0009;background:var(--cap);box-shadow:inset 0 1px 0 #ffffff36,inset 1px 0 1px #ffffff0f,0 1.7px 0 1px #101012,0 3px 3px 1px #10101299,0 3px 0 1px #ffffff40;touch-action:manipulation;transition:filter .1s,transform .08s}
button:hover:enabled{filter:brightness(1.17)}
button:focus-visible{outline:2px solid #7ce1ff;outline-offset:2px;z-index:6}
button:active:enabled{transform:translateY(1.5px);box-shadow:inset 0 1px 3px #0009,0 1px 1px #fff2}
button:disabled{cursor:default;color:#a1a3a5}
button.selected{color:#b2efff;text-shadow:0 0 6px #4fd5ff77}
svg{display:block;width:20px;height:20px;flex:none}
.top{display:flex;align-items:center;justify-content:space-between;margin:0 1px 12px}
.top button{height:36px}
.all{width:83px;letter-spacing:.2px;font-size:10px}
.all svg{width:16px}
.power{width:60px;background:linear-gradient(#30a16f,#0a784b 70%,#08643d);box-shadow:inset 0 1px 1px #91f6bd9c,0 2px 0 1px #061a0f,0 3px 4px #1119;border-color:#12482d}
.power.selected{color:white}
.led{width:5px;height:5px;border-radius:50%;background:#101113;box-shadow:0 1px 0 #fff3,inset 0 1px 1px #000}
.live .led{background:#7bf9a9;box-shadow:0 0 7px 1px #57ee9f80}
.display{height:57px;background:linear-gradient(158deg,#1a242a,#0b1012 47%,#0a0f11);box-shadow:0 1px #ffffff38,inset 0 2px 5px #000a;border:1px solid #101111;border-radius:5px;display:flex;align-items:center;justify-content:space-between;gap:5px;padding:6px 10px;text-align:left;color:#899ca1;font:11px/1.15 Consolas,monospace;text-transform:uppercase}
.live .display{color:var(--ice);text-shadow:0 0 7px #6fdfff44}
.display>div:first-child{min-width:0}
.display strong{display:block;white-space:nowrap;font-size:15px;line-height:1.25;font-weight:600;letter-spacing:.15px;overflow:hidden;text-overflow:ellipsis}
#field{display:block;white-space:nowrap;font-size:11px;letter-spacing:.25px;margin-top:3px;opacity:.9;overflow:hidden;text-overflow:ellipsis}
.volume{text-align:right;font-variant-numeric:tabular-nums}
.volume small{display:block;font:700 9px/1 Arial,sans-serif;letter-spacing:1.1px;opacity:.84}
.volume b{font:24px/1.1 Consolas,monospace}
.input-set,.row,.bottom{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.input-set{margin-top:12px;padding:6px;background:#17181b85;border-radius:6px;box-shadow:inset 0 1px 2px #0c0d0e,0 1px 0 #eee3}
.ivory{font-size:10.7px;color:#22262a;text-shadow:0 1px 0 #f0f0f1;background:linear-gradient(#f4f4f2 3%,#d6d6d3 70%,#c7c8c6);min-height:34px;box-shadow:inset 0 1px 0 #fff,0 1.6px 0 1px #878889,0 2.5px 1px 1px #07080a}
.ivory:disabled{color:#737577}
.ivory.selected{background:linear-gradient(#dcf8ff,#94d3e8);color:#10455c;text-shadow:none}
.ivory.selected::after,.fields button.selected::after{content:'';position:absolute;border-radius:1px;height:2px;bottom:3px;background:#1199c7;width:16px}
.fields button.selected::after{background:#75d2ff}
.ivory:nth-child(5){font-size:9.2px}
.eq svg{width:15px}
.legend,.bottom span,.model{color:#c7c9cc;font-size:9px;letter-spacing:.85px;line-height:11px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:6px}
.legend{margin:12px 2px 5px}
.legend::before,.legend::after{content:'';height:1px;background:#8c8e9288;flex:1}
.four{grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.four button{font-size:9.7px;line-height:11px}
.presets button{flex-direction:column;gap:1px;height:38px}
.presets small{font-size:11px;color:#ccc;font-weight:500}
.fields button:first-child{font-size:9px}
.fields button:last-child{font-size:9px}
.pad{margin:16px auto 0;position:relative;isolation:isolate;width:100%;height:174px;border-radius:7px;border:1px solid #111215;background:linear-gradient(160deg,#3c3e42,#252628);box-shadow:inset 0 1px #fff2,0 1px 1px #fff3}
.corner{width:46%;height:46%;box-shadow:none;position:absolute;background:linear-gradient(145deg,#44464a,#303135);font-size:10px;padding:9px;border:0}
.corner:active:enabled{transform:none;filter:brightness(.78);box-shadow:none}
.tl,.tr{top:0;align-items:flex-start}
.bl,.br{bottom:0;align-items:flex-end}
.tl,.bl{left:0;justify-content:flex-start}
.tr,.br{right:0;justify-content:flex-end}
.tl{clip-path:polygon(0 0,92% 0,15% 100%,0 100%)}
.tr{clip-path:polygon(8% 0,100% 0,100% 100%,85% 100%)}
.bl{clip-path:polygon(0 0,15% 0,92% 100%,0 100%)}
.br{clip-path:polygon(85% 0,100% 0,100% 100%,8% 100%)}
.diamond{width:126px;height:126px;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotate(45deg);display:grid;grid-template-columns:1fr 1fr;border:2px solid #101113;box-shadow:0 0 0 2px #1c1c1f,1px 2px 2px #0008;border-radius:19px;overflow:hidden;background:#121316;gap:1px}
.arrow{border:0;border-radius:0;box-shadow:none;background:linear-gradient(115deg,#494b4f,#37383d);color:#efefef}
.arrow svg{position:absolute;width:23px;height:23px}
.up svg{top:8px;left:8px;transform:rotate(-45deg)}
.right svg{top:8px;right:8px;transform:rotate(45deg)}
.left{grid-row:2;grid-column:1}
.left svg{bottom:8px;left:8px;transform:rotate(-135deg)}
.down svg{bottom:8px;right:8px;transform:rotate(135deg)}
.enter{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%) rotate(-45deg);width:53px;height:53px;box-shadow:inset 0 1px #fff3,0 0 0 3px #191a1b,0 3px 3px 2px #0007;background:linear-gradient(#56595d,#424448)}
.enter:active:enabled{transform:translate(-50%,-49%) rotate(-45deg)}
.home-row{display:flex;justify-content:center;margin:12px auto 0}
.blue{background:linear-gradient(#4794ce,#2567a3 70%,#1c5184);border-color:#12273a;font-size:13px;font-weight:600;width:43%;letter-spacing:1.1px}
.transport{padding:0 2px;gap:10px}
.transport svg{width:24px;height:24px}
.bottom{align-items:center;text-align:center;margin:9px 2px 0;gap:10px}
.bottom>div{display:flex;flex-direction:column;align-items:center}
.bottom span{font-size:9px;gap:3px;margin:6px 0 3px;letter-spacing:.65px}
.bottom button{width:82%}
.bottom button.selected{color:#ffb394}
.center span svg{width:12px;height:12px}
.rocker{width:88%;border-radius:5px;overflow:hidden;border:1px solid #0e0e0f;box-shadow:0 2px 0 1px #101012,0 3px 2px #111}
.rocker button{width:100%;height:42px;box-shadow:inset 0 1px #eee2;border:0;border-radius:0}
.rocker button+button{border-top:1px solid #222}
.rocker svg{width:23px;height:23px}
footer{font:900 28px/1 Georgia,'Times New Roman',serif;letter-spacing:1px;transform:scaleX(1.18);margin:19px auto 6px;width:fit-content;color:#e3e4e4;text-shadow:0 1px 2px #111}
.model{font-size:9px;letter-spacing:1.6px;font-weight:400}
dialog{margin:auto;width:min(364px,94vw);max-height:92dvh;padding:19px 20px 14px;color:#f2f3f5;border-radius:18px;background:linear-gradient(150deg,#303439,#1c1e22 55%);box-shadow:0 20px 65px #000a;border:1px solid #555b60;overflow:auto;overscroll-behavior:contain;font:14px/1.45 Arial,sans-serif;color-scheme:dark}
dialog::backdrop{background:#080a0cb0;backdrop-filter:blur(3px)}
dialog header,.line,.readout,.scale,.tabs{display:flex;align-items:center;justify-content:space-between;gap:12px}
dialog header{margin-bottom:16px}
dialog header small{letter-spacing:2px;font-size:10px;color:var(--ice)}
dialog h2{font:bold 21px/1.3 Arial,sans-serif;margin:3px 0}
dialog button{font-size:14px;min-height:42px;border-radius:8px;}
dialog button:disabled{opacity:.45}
dialog button.chosen,dialog button.go{background:linear-gradient(#317395,#205575);border-color:#6dbee0;color:white}
button.close,.scale button{width:43px}
dialog p{font-size:13.5px;color:#c4cad0;margin:17px 0 10px}
.tabs button{flex:1}
.choices{display:grid;gap:10px;grid-template-columns:1fr 1fr}
.three{grid-template-columns:repeat(3,1fr)}
.wide{width:100%}
.amp-list{display:grid;gap:9px}
.amp-list button{justify-content:space-between;padding:0 15px;min-height:48px;font-size:15px}
.amp-list button:after{content:'›';font-size:21px;color:var(--ice)}
.amp-back{margin-top:15px;background:#191c20;color:var(--ice)}
.line{padding:11px 0;border-bottom:1px solid #ffffff18}
.line b,.readout b{font:600 14px Consolas,monospace;color:var(--ice);text-align:right}
.adjust{margin-top:15px}
.readout{margin-bottom:5px}
.track{flex:1;height:5px;position:relative;background:#0f1113;border-radius:3px;box-shadow:0 1px #fff2}
.track::before{content:'';position:absolute;top:-4px;bottom:-4px;left:50%;width:1px;background:#888}
.track i{display:block;position:absolute;top:0;bottom:0;left:min(50%,var(--pos));right:calc(100% - max(50%,var(--pos)));background:#6dc7eb;border-radius:3px}
.track i::after{content:'';display:block;position:absolute;top:-3px;left:clamp(-4px,calc((var(--pos) - 50%) * 100),100%);height:11px;width:4px;border-radius:2px;background:#c4f2ff}
.inactive i{display:none}
#feedback{color:#9cddf6;font-size:13px}
#feedback:not(:empty){margin-top:12px}
#notice:not(:empty){position:fixed;left:50%;bottom:8vh;transform:translateX(-50%);width:max-content;max-width:min(330px,92vw);border:1px solid #59636a;border-radius:12px;padding:12px 16px;background:#101519;box-shadow:0 5px 14px #0005;z-index:20;pointer-events:none}
@media(max-width:330px){.case{padding-inline:14px}}
:host{container-type:inline-size}
.equipment{display:grid;grid-template-columns:minmax(0,1fr) 272px;align-items:start;gap:clamp(26px,5cqw,74px);max-width:1230px;margin:auto;padding-inline:clamp(16px,4cqw,56px)}
#amp{container-type:inline-size;position:sticky;top:clamp(70px,27vh,320px);margin-top:clamp(24px,15vh,154px);isolation:isolate;font-family:Arial,Helvetica,sans-serif;user-select:none}
@container (max-width:740px){
  .equipment{grid-template-columns:minmax(0,1fr);padding-inline:clamp(4px,2.6cqw,15px);gap:24px}
  #amp{position:relative;top:auto;width:min(100%,590px);margin:0 auto}
}
.lid{height:2.25cqw;background:repeating-linear-gradient(0deg,#0000 0 .2cqw,#1115 .23cqw .32cqw),linear-gradient(100deg,#636568,#292b2f 60%,#3a3b40);clip-path:polygon(5% 0,95% 0,100% 100%,0 100%)}
.lid:before{content:"";display:block;width:73%;height:75%;margin:auto;background:repeating-linear-gradient(90deg,#08090a90 0 3cqw,transparent 3cqw 3.6cqw);transform:perspective(18cqw) rotateX(24deg)}
.fascia{position:relative;z-index:1;border-radius:.4cqw;overflow:hidden;border:1px solid #101013;box-shadow:0 1px 0 #111,0 1.4cqw 1.5cqw #0005,0 3cqw 4cqw -2cqw #000b}
.metal{background:repeating-linear-gradient(0deg,#fff0 0px,#fff0 1px,#fff1 1.2px,#0001 2px,#0000 2.5px),linear-gradient(100deg,#38393c,#28292c 19%,#1b1c1f 60%,#262629 88%,#1d1e21);box-shadow:inset 1px 0 #ffffff2b,inset -1px 0 #0006,inset 0 1px #ffffff54}
.brand{display:flex;align-items:center;justify-content:space-between;padding:0 2.3cqw 0 3.5cqw;height:6.5cqw}
.brand span{font:900 3.2cqw/1 Georgia,'Times New Roman',serif;letter-spacing:.03em;color:#ededed;transform:scaleX(1.3);text-shadow:0 1px 1px #000,0 -1px 0 #fff5}
.brand i{background:linear-gradient(120deg,#a68037,#fce8af 54%,#bd9949);border-radius:.25cqw;color:#17150e;font:700 1.06cqw/1.3 Arial,sans-serif;padding:.12cqw;box-shadow:0 0 0 1px #0008;text-align:center}
.brand b{display:block;color:#f6df9c;background:#121213;font:700 .85cqw/1.4 Arial,sans-serif;letter-spacing:.15em}
.glass{position:relative;display:grid;justify-items:center;background:linear-gradient(119deg,#ffffff10 3%,#ffffff05 23%,transparent 23.2%),linear-gradient(166deg,#2a2b30,#0c0e11 45%,#07080b 70%,#131419);border-block:1px solid #050608;box-shadow:inset 0 1px #ffffff1a}
.phosphor{width:78%;color:#eefcff;padding:1.65cqw 0 1.4cqw;text-shadow:0 0 .6cqw #c3efff69;transition:opacity .18s}
.flags,.strip{display:flex;align-items:center;justify-content:center;gap:2.2cqw;font:600 clamp(9px,1.55cqw,14px)/1.15 Arial,sans-serif;letter-spacing:.05em}
.flags span{color:#9db1bc38;text-shadow:none;white-space:nowrap}
.flags span.lit{color:inherit;text-shadow:inherit}
#matrix{width:100%;height:6.2cqw;display:block;margin:1.55cqw auto;color:inherit;filter:drop-shadow(0 0 .26cqw #aedfff55) drop-shadow(0 0 .75cqw #b9e8ff27)}
.strip{white-space:nowrap;text-transform:uppercase;color:#d0e7ee;font-size:clamp(10px,1.85cqw,16px);font-weight:500;letter-spacing:.11em;gap:0}
#ampField{overflow:hidden;text-overflow:ellipsis}
#ampField:not(:empty):after{display:inline-block;content:'';height:.8em;width:1px;margin:0 2.6cqw;background:#a5c8db73}
.amp-level{font-size:.85em}
#ampVol{font:600 1.28em/1 Consolas,monospace;letter-spacing:.02em}
#amp:not([data-state=on]) .strip,#amp:not([data-state=on]) .flags{visibility:hidden}
#amp:not([data-state=on]) #matrix{color:#79878b;filter:none}
.switches{display:flex;justify-content:center;background:linear-gradient(#1d1e21,#111215);border-block:1px solid #030405;box-shadow:inset 0 1px #fff1}
.switches button{font:500 clamp(10px,1.44cqw,13px)/1 Arial,sans-serif;letter-spacing:.07em;padding:0 2.6cqw;min-height:clamp(34px,5.1cqw,43px);min-width:21%;color:#d6d8da;border:0;border-inline:1px solid #07080a;border-radius:0;background:linear-gradient(#303136,#191a1e 88%,#101114);box-shadow:inset 0 1px #ffffff35,inset 0 -1px #000}
.switches button:focus-visible{outline-offset:-3px}
.switches button:hover:enabled{filter:brightness(1.38)}
.switches button:disabled{color:#87888b}
.deck{height:19.5cqw;position:relative;border-top:.8cqw solid #101113;color:#c7c8cc;font-size:1cqw;text-align:center;letter-spacing:.04em;line-height:1.2;text-shadow:0 1px 1px #0009}
.power-section,.selector,.master,.ports,.model-no{position:absolute}
.power-section{left:3cqw;top:1.4cqw;display:grid;justify-items:center;gap:.75cqw}
.power-section svg{height:1.45cqw;width:1.45cqw}
.power-section i{background:#141518;width:.38cqw;height:.83cqw;border-radius:1cqw;box-shadow:0 0 0 1px #0006}
#amp[data-state=on] .power-section i{background:#bbff60;box-shadow:0 0 .6cqw #acff00,0 0 1.45cqw #adff4788}
.dial{width:4.35cqw;aspect-ratio:1;margin:.52cqw auto 0;border-radius:50%;border:1px solid #0d0e10;background:radial-gradient(closest-side,#fff1,transparent 88%,#0003 96%,#0009),repeating-radial-gradient(circle,#0000 0 1px,#0001 1px 1.5px),conic-gradient(from -28deg,#0d0d10,#242629 11%,#6d6e72 16%,#24252a 22%,#101113 32%,#1d1e21 43%,#424448 50%,#141518 58%,#0a0b0c 70%,#54565a 80%,#2e2f33 84%,#0d0d10 98%);box-shadow:inset 0 1px #ffffff42,0 0 0 .38cqw #101114,0 -.45cqw .15cqw .48cqw #070709,0 .02cqw 0 .53cqw #ffffff29,.25cqw .7cqw 1.1cqw #000d}
.selector{top:1.6cqw;right:24.4cqw}
.selector .dial{width:9.7cqw;margin-top:1.5cqw}
.master{top:1.6cqw;right:5.5cqw}
.master .dial{width:12.25cqw;margin-top:1.5cqw}
.model-no{bottom:.95cqw;right:1.75cqw;font-size:.88cqw}
.model-no span{margin-left:.9cqw;font-size:1.02cqw}
.ports{display:flex;bottom:3cqw;left:3cqw;gap:2.5cqw;align-items:center}
.ports span{display:grid;justify-items:center;gap:1cqw}
.ports span:first-child{margin-right:8.6cqw}
.ports i{display:block;width:2.6cqw;height:2.6cqw;border-radius:50%;background:radial-gradient(#030306 21%,#161719 27%,#020205 42%,#2f3034 46%,#111215 60%,#040405 65%);box-shadow:0 1px 1px #fff3}
.ports span:first-child i{background:radial-gradient(#040405 34%,#453824 38%,#efd398 47%,#ad955d 54%,#faf1c6 60%,#101113 65%)}
.ports span:last-child i{background:linear-gradient(#08090b 55%,#2a292c 55% 90%,black 90%);border:.28cqw solid #9c9ba0;border-radius:.38cqw;width:4cqw;height:1.95cqw;box-shadow:0 0 0 .28cqw #080809}
.feet{display:flex;justify-content:space-between;padding:0 4cqw}
.feet:before,.feet:after{content:"";width:11cqw;height:1.7cqw;border-radius:0 0 45% 45%;background:linear-gradient(90deg,#101013,#48494d 17%,#101113 45%,#050608 82%,#303136 95%,#0b0c0e);box-shadow:0 .55cqw .7cqw #0008}
@container (max-width:480px){
  .phosphor{width:92%;padding-block:2.5cqw}
  #matrix{height:8cqw;margin-block:2.2cqw}
  .flags{font-size:clamp(7px,2.25cqw,10px);letter-spacing:.025em;gap:2.1cqw}
  .strip{font-size:clamp(9px,3.05cqw,14px)}
  .switches button{padding-inline:5cqw}
}
`;
  function keypad() {
    return `
    <style>${css}</style>
    <ha-card>
      <div class="equipment">
      ${faceplate()}
      <main class="case" aria-label="Sony receiver remote">
        <div class="top">
          ${key('room',svg('room')+' ALL ON','Turn on the receiver and configured room devices','all')}
          <span class="led"></span>
          ${key('power',svg('power'),'Receiver power','power')}
        </div>
        <section class="display" aria-live="polite" aria-atomic="true">
          <div><strong id="source"></strong><span id="field"></span></div>
          <div class="volume"><small>VOL</small><b id="vol"></b></div>
        </section>
        <div class="input-set">
          ${sources.map((s,i)=>key('input:'+i,i===4?'BLUETOOTH':s,'Select '+s,'ivory')).join('')}
          ${key('eq',svg('eq')+' EQ','Equalizer and speaker levels','ivory eq')}
        </div>
        <div class="legend">CUSTOM PRESET</div>
        <div class="row four presets">
          ${presets.slice(0,4).map((s,i)=>key('preset:'+i,`<small>${i+1}</small>${s.toUpperCase()}`,'Recall '+s+' preset')).join('')}
        </div>
        <div class="legend">SOUND FIELD</div>
        <div class="row four fields">
          ${key('stereo','2CH /<br>MULTI','Switch between 2ch Stereo and Multi Ch Stereo')}
          ${key('mode:3','A.F.D.','A.F.D.')}
          ${key('mode:4','DOLBY','Dolby Surround')}
          ${key('mode:5','NEURAL:X','Neural:X')}
        </div>
        <div class="pad">
          ${key('display','DISPLAY','Receiver and room status','corner tl')}
          ${key('amp','AMP MENU','Amp menu','corner tr')}
          ${key('back','BACK','Cancel selection or return to status','corner bl')}
          ${key('options','OPTIONS','Sound Optimizer, Pure Direct and preset undo','corner br')}
          <div class="diamond">
            ${['up','right','down','left'].map((s,i)=>key(s,svg('up'),['Previous sound field','Next input','Next sound field','Previous input'][i],'arrow '+s)).join('')}
            ${key('enter',svg('enter'),'Apply selection or open equalizer','enter')}
          </div>
        </div>
        <div class="home-row">${key('home','HOME','Room controls','blue')}</div>
        <div class="legend" id="queue">JUKEBOX</div>
        <div class="row transport">
          ${key('prev',svg('prev'),'Previous track')}${key('play',svg('play'),'Play or pause')}${key('next',svg('next'),'Next track')}
        </div>
        <div class="bottom">
          <div>${key('mute',svg('mute'),'Mute or unmute the receiver')}<span>MUTING</span></div>
          <div class="center">${key('stop',svg('stop'),'Stop playback','stop')}<span>${svg('speaker')} VOL</span>
            <div class="rocker">${key('louder',svg('plus'),'Volume up')}${key('quieter',svg('minus'),'Volume down')}</div>
          </div>
          <div>${key('levels',svg('eq'),'Adjust speaker levels')}<span>LEVEL</span></div>
        </div>
        <footer>SONY</footer><div class="model">STR-DN1080</div>
      </main>
      </div>
      <dialog aria-labelledby="panelTitle">
        <header><div><small>STR-DN1080</small><h2 id="panelTitle"></h2></div>${key('close',svg('close'),'Close','close')}</header>
        <section id="inside"></section>
        <div id="feedback" role="status"></div>
      </dialog>
      <div id="notice" role="status"></div>
    </ha-card>`;
  }
  class SonyRemote extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({mode:'open'});
      this.shadowRoot.innerHTML = keypad();
      this.$ = selector => this.shadowRoot.querySelector(selector);
      this.buttons = [...this.shadowRoot.querySelectorAll('main button')];
      this.displayPage=0;
      this.brightness=0;
      this.$('#displayMode').addEventListener('click',()=>{
        this.displayPage=(this.displayPage+1)%3;
        this.paintFaceplate();
      });
      this.$('#dimmer').addEventListener('click',()=>{
        this.brightness=(this.brightness+1)%3;
        this.$('.phosphor').style.opacity=[1,.72,.48][this.brightness];
      });
      this.dialog = this.$('dialog');
      this.dialog.addEventListener('close',()=>{
        if(!this.dialog.open){this.panel=null;this.confirming=null;this.fromAmp=false;}
      });
      this.shadowRoot.addEventListener('click',e=>{
        const button = e.target.closest('button[data-op]');
        if (!button || button.disabled) return;
        e.stopPropagation();
        const session=this.session;
        this.run(button.dataset.op).catch(err=>{
          if(session===this.session)this.report(err?.message||'Action failed');
        });
      });
    }
    static getStubConfig(){return {...defaults};}
    getCardSize(){return 16;}
    setConfig(c) {
      const cfg={...defaults,...c};
      for(const x of ['entity','jukebox']) {
        if(x==='jukebox'&&cfg[x]==='')continue;
        if(typeof cfg[x]!=='string'||!/^media_player\.[a-z0-9_]+$/.test(cfg[x])) throw Error(`Invalid ${x}`);
      }
      if(typeof cfg.eq_host!=='string'||(cfg.eq_host&&(!/^(\d{1,3}\.){3}\d{1,3}$/.test(cfg.eq_host)||cfg.eq_host.split('.').some(s=>+s>255||String(+s)!==s))))throw Error('Use an IPv4 address for eq_host');
      for(const x of ['lights','tvs']) {
        const pattern=x==='lights'?/^light\.[a-z0-9_]+$/:/^media_player\.[a-z0-9_]+$/;
        if(!Array.isArray(cfg[x])||cfg[x].some(id=>typeof id!=='string'||!pattern.test(id))) throw Error('Invalid '+x);
      }
      const ids=[cfg.entity,...cfg.tvs,...cfg.lights];
      if(new Set(ids).size!==ids.length)throw Error('Use each room device only once');
      // A confirmation must never survive a switch to a different receiver.
      if(this.dialog.open)this.dialog.close();
      this.confirming=null;this.fromAmp=false;this.panel=null;
      this.invalidate();
      this.cfg=cfg;this.ids=ids;
      this.names=['Receiver',...this.cfg.tvs.map((_,i)=>'TV '+(i+1)),...this.cfg.lights.map((_,i)=>'Light '+(i+1))];
      this.$('.all').style.visibility=this.ids.length>1?'visible':'hidden';
      this.$('.transport').style.display=this.cfg.jukebox?'grid':'none';
      this.$('#queue').style.display=this.cfg.jukebox?'flex':'none';
      this.$('[data-op=stop]').style.visibility=this.cfg.jukebox?'visible':'hidden';
      this.eqIDs=null; this.last=null; this.cursor=null;
      this.displayPage=0;
      if (this.home) this.hass=this.home;
    }
    invalidate(){
      // A reply from a previous receiver or connection cannot authorize another call.
      this.session={};
      this.adjusting=this.writing=this.recalling=this.starting=this.changing=this.powering=false;
      this.confirming=this.cursor=null;
      clearTimeout(this.timer);clearTimeout(this.clearNotice);
      this.$('#notice').textContent=this.$('#feedback').textContent='';
    }
    scanLevels(){
      const states=this.home.states;
      this.checked=Date.now();
      const found=this.cfg.eq_host?Object.keys(states).filter(id=>id.startsWith('number.')&&states[id]?.attributes?.sony_host===this.cfg.eq_host):[];
      this.eqIDs=levels.map(([target])=>{
        const matches=found.filter(id=>states[id].attributes.sony_target===target);
        return matches.length===1?matches[0]:null;
      });
    }
    set hass(ha) {
      this.home=ha?.states?ha:{states:{},connected:false};
      if(!this.cfg) return;
      const states=this.home.states;
      if((this.wasConnected&&!this.connected)||(this.wasOn&&!this.on))this.invalidate();
      const reconnect=this.connected&&!this.wasConnected;
      this.wasConnected=this.connected;this.wasOn=this.on;
      if(reconnect||!this.eqIDs || this.eqIDs.some((id,i)=>id && (states[id]?.attributes?.sony_target!==levels[i][0]||states[id]?.attributes?.sony_host!==this.cfg.eq_host)) ||
        (this.cfg.eq_host && Date.now()-this.checked>5000))this.scanLevels();
      const next=[...this.ids,this.cfg.jukebox,...this.eqIDs].map(id=>states[id]);
      next.push(this.connected,this.on);
      if(this.last && this.last.every((v,i)=>v===next[i]))return;
      this.last=next;
      this.paint();
    }
    get connected(){return this.home?.connected!==false&&typeof this.home?.callService==='function';}
    get receiver(){return this.connected?this.home.states[this.cfg.entity]:undefined;}
    get on(){return ok(this.receiver)&&['on','idle','playing','paused','buffering'].includes(this.receiver.state);}
    get canPower(){return this.on||(ok(this.receiver)&&['off','standby'].includes(this.receiver.state));}
    get jukebox(){return this.connected&&this.cfg.jukebox?this.home.states[this.cfg.jukebox]:undefined;}
    get attrs(){return this.receiver?.attributes||{};}
    get extra(){
      if(!this.on)return {};
      const active=this.eqIDs.map(id=>id&&this.home.states[id]).filter(s=>ok(s)&&s.attributes?.sony_power==='active');
      // A coordinator update may reach the eight entities in separate HA events.
      return (active.find(s=>s.attributes.sony_pure_direct==='on')||active[0])?.attributes||{};
    }
    get inputs(){return Array.isArray(this.attrs.source_list)?sources.filter(s=>this.attrs.source_list.includes(s)):[];}
    get fields(){return Array.isArray(this.attrs.sound_mode_list)?modes.filter(s=>this.attrs.sound_mode_list.includes(s)):[];}
    get vol(){
      const v=this.attrs.volume_level;
      return Number.isFinite(v)&&v>=0&&v<=1 ? String(Math.round(v*55)).padStart(2,'0') : '—';
    }
    canAdjust(cmd){
      if(!this.on||this.adjusting)return false;
      if(cmd==='mute')return typeof this.attrs.is_volume_muted==='boolean';
      return this.vol!=='—'&&(cmd==='louder'?+this.vol<55:+this.vol>0);
    }
    readLevel(i){
      const id=this.eqIDs[i], n=this.home.states[id], a=n?.attributes;
      if(!id||!this.on||!ok(n)||n.entity_id!==id||!number(n.state)||a?.sony_power!=='active'||
         a.sony_host!==this.cfg.eq_host||a.sony_target!==levels[i]?.[0]||
         (i<4&&(a.sony_pure_direct!=='off'||this.extra.sony_pure_direct==='on')))return null;
      const {min,max,step}=a, value=+n.state;
      if(!Number.isFinite(min)||!Number.isFinite(max)||min>=max||min< -10||max>10||
         step!==(i<4?1:.5)||min%step||max%step||value<min||value>max||value%step)return null;
      return {id,min,max,step,value};
    }
    paintFaceplate(){
      const a=this.attrs, on=this.on, extra=this.extra;
      const state=on?'on':this.canPower?'standby':'offline';
      const pure=on&&extra.sony_pure_direct==='on';
      const processing=on&&extra.sony_pure_direct==='off';
      const tone=processing&&[0,1,2,3].some(i=>!!this.readLevel(i)?.value);
      const field=pure?'PURE.DIRECT':typeof a.sound_mode==='string'?a.sound_mode:'';
      const vol=!on?'—':a.is_volume_muted===true?'MUTING':this.vol;
      const input=a.source==='Bluetooth Audio'?'BLUETOOTH':typeof a.source==='string'&&a.source?a.source:'MAIN ZONE';
      const pages=[input,panelFields[modes.indexOf(field)]||field||'--',vol==='MUTING'?vol:'VOL '+(vol==='—'?'--':vol)];
      const amp=this.$('#amp');
      amp.dataset.state=state;
      this.$('#displayMode').disabled=!on;
      this.$('#ampVol').textContent=vol;
      this.$('#ampField').textContent=on?field:'';
      this.$('#ampOpt').classList.toggle('lit',processing&&['low','normal'].includes(extra.sony_optimizer));
      this.$('#ampEq').classList.toggle('lit',tone);
      this.$('#ampPure').classList.toggle('lit',pure);
      this.$('#ampDolby').classList.toggle('lit',on&&field==='Dolby Surround');
      this.$('#ampNeural').classList.toggle('lit',on&&field==='Neural:X');
      writeMatrix(this.$('#matrix'),on?pages[this.displayPage]:state.toUpperCase());
    }
    paint(){
      if(!this.cfg||!this.home||!this.eqIDs)return;
      const a=this.attrs,on=this.on, muted=a.is_volume_muted===true, player=this.jukebox;
      if(this.cursor&&!(this.cursor.kind==='input'?this.inputs:this.fields).includes(this.cursor.value))this.cursor=null;
      if(!on){
        this.cursor=null;
        if(this.panel==='preset'&&this.dialog.open){this.confirming=null;this.dialog.close();}
      }
      this.paintFaceplate();
      this.$('main').classList.toggle('live',on);
      this.$('#source').textContent=this.cursor?.value||(on?a.source||'MAIN ZONE':this.canPower?'STANDBY':'OFFLINE');
      this.$('#field').textContent=this.cursor?(this.cursor.kind==='mode'?'FIELD':'INPUT')+' · PRESS CENTER':on?a.sound_mode||'STR-DN1080':'STR-DN1080';
      this.$('#vol').textContent=!on?'—':muted?'MUT':this.vol;
      this.$('#queue').textContent=`JUKEBOX · ${player?.state==='playing'?'PLAYING':player?.state==='paused'?'PAUSED':ok(player)?'READY':'OFFLINE'}`;
      for(const b of this.buttons){
        const [cmd,k]=b.dataset.op.split(':');
        let enabled=on,active=false;
        switch(cmd) {
          case 'power':enabled=this.canPower&&!this.powering&&!this.starting;active=on; break;
          case 'room':enabled=this.connected&&this.ids.length>1&&!this.starting&&!this.powering;break;
          case 'display': case 'home': case 'back': case 'amp': case 'eq': case 'levels':case 'options': enabled=true; break;
          case 'input': enabled=on&&this.inputs.includes(sources[k]); active=on&&a.source===sources[k]; break;
          case 'mode': enabled=on&&this.fields.includes(modes[k]); active=on&&a.sound_mode===modes[k]; break;
          case 'stereo': enabled=on&&this.fields.includes(modes[a.sound_mode===modes[1]?0:1]);active=on&&modes.slice(0,2).includes(a.sound_mode);break;
          case 'louder':case 'quieter':enabled=this.canAdjust(cmd);break;
          case 'mute':enabled=this.canAdjust(cmd);active=on&&muted===true;break;
          case 'prev':case 'next':case 'play':case 'stop':{
            enabled=canPlay(player,cmd);
          }
        }
        b.disabled=!enabled;
        b.classList.toggle('selected',active);
        if(['input','stereo','mode','power','mute'].includes(cmd)) b.setAttribute('aria-pressed',String(!!active));
      }
      if(this.dialog.open)this.updatePanel();
    }
    openPanel(page,k) {
      this.cancelCursor();
      this.fromAmp=page!=='amp'&&this.dialog.open&&(this.panel==='amp'||this.fromAmp);
      this.panel=page;
      this.$('#feedback').textContent='';
      this.$('#panelTitle').textContent={...ampPages,home:'Room',amp:'AMP MENU',preset:`Recall ${presets[k]}?`}[page];
      const body=this.$('#inside');
      if(page==='amp'){
        body.innerHTML=`<div class="amp-list">${Object.entries(ampPages).map(([op,title])=>key('jump:'+op,title,'Open '+title)).join('')}</div>`;
      } else if(page==='eq'||page==='levels'){
        const start=page==='eq'?0:4;
        body.innerHTML=`<div class="tabs">${key('eq','EQ','Equalizer','eqtab')}${key('levels','Levels','Speaker levels','leveltab')}</div>
          <p>${start?'Individual speaker trims · 0.5 dB steps':'Tone controls · 1 dB steps'}</p>
          ${levels.slice(start,start+4).map(([target,name],j)=>`<div class="adjust" data-index="${start+j}">
            <div class="readout"><span>${name}</span><b></b></div>
            <div class="scale">${key('less:'+(start+j),svg('minus'),'Decrease '+name)}<div class="track"><i></i></div>${key('more:'+(start+j),svg('plus'),'Increase '+name)}</div></div>`).join('')}
          <p id="info"></p>`;
        this.$(start?'.leveltab':'.eqtab').classList.add('chosen');
      } else if(page==='menu'){
        body.innerHTML=`<div class="choices">${modes.map((s,i)=>key('mode:'+i,s,s)).join('')}</div><p>Available modes depend on the input and audio format.</p>`;
      } else if(page==='options'){
        body.innerHTML=`<p>Sound Optimizer</p><div class="choices three">${['Normal','Low','Off'].map(s=>key('optimizer:'+s.toLowerCase(),s,'Sound Optimizer '+s)).join('')}</div>
          <p>Pure Direct bypasses EQ and Sound Optimizer.</p><div class="choices">${key('pure:on','On','Pure Direct on')}${key('pure:off','Off','Pure Direct off')}</div>
          <p id="info"></p>${key('preset:4','Undo Sony preset','Undo Sony preset','wide')}`;
      } else if(page==='preset'){
        this.confirming=Number(k);
        body.innerHTML=`<p>Saved settings may change the input, sound field or volume. ${['','','Party also powers Zone 2 and the HDMI Zone.','Night may start the sleep timer.','Undo recalls the settings from before the preset.'][k]}</p>
          <div class="choices">${key('close','Cancel','Cancel')}${key('confirm','Recall','Confirm '+presets[k],'go')}</div>`;
      } else if(page==='display'){
        body.innerHTML=['Input','Sound field','Main volume','Sound Optimizer','Pure Direct','Jukebox'].map((s,i)=>`<div class="line">${s}<b id="detail${i}"></b></div>`).join('')+`<p>Pad up / down browses sound fields. Left / right browses inputs. Press the center to apply, or Back to cancel.</p>`;
      } else {
        body.innerHTML=this.names.map((s,i)=>`<div class="line">${s}<b id="room${i}"></b></div>`).join('')+(this.ids.length>1?`<p>All On powers these devices without sending a volume or input command.</p>${key('room','All on','Start the room','wide go')}`:'');
      }
      if(this.fromAmp)body.insertAdjacentHTML('beforeend',key('amp','‹  AMP MENU','Back to amp menu','amp-back wide'));
      if(!this.dialog.open)this.dialog.showModal();
      else this.$('.close').focus({preventScroll:true});
      this.updatePanel();
    }
    updatePanel(){
      const extra=this.extra, on=this.on;
      if(['eq','levels'].includes(this.panel)){
        const isEQ=this.panel==='eq';
        for(const row of this.shadowRoot.querySelectorAll('.adjust')){
          const reading=this.readLevel(+row.dataset.index);
          const valid=!!reading;
          const {min,max,step,value:v=0}=reading||{};
          row.querySelector('b').textContent=valid?db(v)+' dB':'—';
          row.querySelector('i').style.setProperty('--pos',valid?`${(v+10)*5}%`:'50%');
          row.classList.toggle('inactive',!valid);
          const buttons=row.querySelectorAll('button');
          buttons[0].disabled=!valid||this.writing||this.changing||!(v-step>=min);
          buttons[1].disabled=!valid||this.writing||this.changing||!(v+step<=max);
        }
        this.$('#info').textContent=this.eqIDs.every(id=>!id)?'Add the receiver IP in the Sony STR-DN1080 Remote integration and set eq_host on the card.':!on?'Turn on the receiver to make adjustments.':isEQ&&extra.sony_pure_direct==='on'?'Turn off Pure Direct in Options to use the EQ.':!extra.sony_power?'Waiting for the receiver to report its levels.':'Each press changes one setting on the receiver.';
      } else if(this.panel==='menu'||this.panel==='options'){
        for(const b of this.shadowRoot.querySelectorAll('#inside button')){
          const [op,k]=b.dataset.op.split(':');
          b.disabled=op!=='amp'&&(!on||(op==='mode'&&!this.fields.includes(modes[k]))||(op==='optimizer'&&extra.sony_pure_direct==='on')||(['pure','optimizer'].includes(op)&&(this.writing||this.changing)));
          b.classList.toggle('chosen',on&&({mode:this.attrs.sound_mode===modes[k],pure:extra.sony_pure_direct===k,optimizer:extra.sony_optimizer===k}[op]||false));
        }
        if(this.panel==='options')this.$('#info').textContent=!on?'Receiver unavailable or in standby':!extra.sony_power?'Status requires an EQ-enabled receiver entry and eq_host.':'';
      } else if(this.panel==='home'){
        this.ids.forEach((id,i)=>{this.$('#room'+i).textContent=!this.connected?'offline':this.home.states[id]?.state||'unavailable';});
        const start=this.$('#inside [data-op=room]');
        if(start)start.disabled=!this.connected||this.starting||this.powering;
      } else if(this.panel==='display'){
        [on&&this.attrs.source,on&&this.attrs.sound_mode,on&&(this.attrs.is_volume_muted===true?'Muted':this.vol+' / 55'),on&&extra.sony_optimizer,on&&extra.sony_pure_direct,this.jukebox?.state]
          .forEach((v,i)=>{this.$('#detail'+i).textContent=v||'—';});
      } else if(this.panel==='preset'){this.$('[data-op=confirm]').disabled=!on||!!this.recalling;}
    }
    cancelCursor(){clearTimeout(this.timer);this.cursor=null;this.paint();}
    report(message){
      clearTimeout(this.clearNotice);
      const n=this.$('#notice');n.textContent='';
      const el=this.dialog.open?this.$('#feedback'):n;
      el.textContent=message;
      this.clearNotice=setTimeout(()=>{el.textContent='';},4000);
    }
    call(domain,service,id,data={}) {
      if(!id)throw Error('Missing Home Assistant entity');
      if(!this.connected||!this.isConnected)throw Error('Home Assistant is disconnected.');
      return this.home.callService(domain,service,data,{entity_id:id});
    }
    async run(op) {
      if(!this.cfg||!this.home||!this.isConnected||typeof op!=='string')return;
      const [cmd,k,...unexpected]=op.split(':');
      if(unexpected.length)return;
      const session=this.session;
      const player=(service,data)=>this.call('media_player',service,this.cfg.entity,data);
      const sound=(name,value)=>this.call('songpal','set_sound_setting',this.cfg.entity,{name,value});
      if(cmd==='close'){this.confirming=null;this.dialog.close();return;}
      if(cmd==='room'){
        if(this.starting||this.powering||this.ids.length<2||!this.connected)return;
        this.starting=true;
        this.openPanel('home');
        this.report('Starting the room…');
        try{
          const results=await Promise.allSettled(this.ids.map(async id=>{
            if(session===this.session)await this.call(id.split('.')[0],'turn_on',id);
          }));
          if(session!==this.session)return;
          const errors=this.names.filter((_,i)=>results[i].status==='rejected');
          this.report(errors.length?'Command failed for '+errors.join(', '):'Power commands sent. Status updates above.');
        }finally{if(session===this.session){this.starting=false;this.paint();}}
        return;
      }
      if(cmd==='jump'&&this.panel==='amp'&&Object.hasOwn(ampPages,k))return this.openPanel(k);
      if(cmd==='preset'&&(!this.on||this.recalling||!/^[0-4]$/.test(k)))return;
      if(['levels','eq','display','home','amp','options','preset'].includes(cmd))return this.openPanel(cmd,k);
      if(cmd==='back'){if(this.cursor)this.cancelCursor();else this.report('Use the arrows to browse, then press the center.');return;}
      if(!this.connected)return;
      if(cmd==='power'){
        if(!this.canPower||this.powering||this.starting)return;
        this.powering=true;this.paint();
        try{await player(this.on?'turn_off':'turn_on');}
        finally{if(session===this.session){this.powering=false;this.paint();}}
        return;
      }
      if(['prev','next','play','stop'].includes(cmd)){
        if(!canPlay(this.jukebox,cmd))return;
        return this.call('media_player',{prev:'media_previous_track',next:'media_next_track',play:'media_play_pause',stop:'media_stop'}[cmd],this.cfg.jukebox);
      }
      if(!this.on)throw Error('Turn on the receiver first.');
      if(['left','right','up','down'].includes(cmd)){
        const input=['left','right'].includes(cmd),kind=input?'input':'mode', list=input?this.inputs:this.fields;
        if(!list.length)return;
        const current=this.cursor?.kind===kind?this.cursor.value:input?this.attrs.source:this.attrs.sound_mode;
        const d=['up','left'].includes(cmd)?-1:1;
        const pos=list.indexOf(current);
        this.cursor={kind,value:list[pos<0?(d<0?list.length-1:0):(pos+d+list.length)%list.length]};
        clearTimeout(this.timer);this.timer=setTimeout(()=>this.cancelCursor(),10000);
        this.paint();return;
      }
      if(cmd==='enter'){
        if(!this.cursor)return this.openPanel('eq');
        const {kind,value}=this.cursor;
        return this.run(kind+':'+(kind==='mode'?modes:sources).indexOf(value));
      }
      this.cancelCursor();
      if(cmd==='input'&&this.inputs.includes(sources[k]))return player('select_source',{source:sources[k]});
      if(cmd==='mode'&&this.fields.includes(modes[k])){
        if(this.dialog.open)this.dialog.close();
        return player('select_sound_mode',{sound_mode:modes[k]});
      }
      if(cmd==='stereo')return this.run(this.attrs.sound_mode===modes[1]?'mode:0':'mode:1');
      if(['mute','louder','quieter'].includes(cmd)&&this.canAdjust(cmd)){
        this.adjusting=true;this.paint();
        try{
          if(cmd==='mute')await player('volume_mute',{is_volume_muted:!this.attrs.is_volume_muted});
          else await player(cmd==='louder'?'volume_up':'volume_down');
        }finally{if(session===this.session){this.adjusting=false;this.paint();}}
        return;
      }
      if(cmd==='confirm'&&this.panel==='preset'&&this.dialog.open&&!this.recalling){
        const slot=this.confirming;
        if(!Number.isInteger(slot)||slot<0||slot>=presets.length)return;
        this.recalling=true;this.updatePanel();
        try{
          await sound('sceneSelection',['movie','music','party','night','off'][slot]);
          if(session!==this.session)return;
          if(this.panel==='preset')this.dialog.close();
          this.report(presets[slot]+' request sent');
        }finally{if(session===this.session){this.recalling=false;this.paint();}}
        return;
      }
      if(cmd==='optimizer'||cmd==='pure'){
        if(this.changing||this.writing||this.panel!=='options'||!this.dialog.open)return;
        if(!(cmd==='pure'?['on','off']:['normal','low','off']).includes(k))return;
        this.scanLevels();
        if(cmd==='optimizer'&&this.extra.sony_pure_direct==='on')return;
        const target=this.eqIDs.find(id=>id&&ok(this.home.states[id]));
        this.changing=true;this.paint();
        try{
          await sound(cmd==='pure'?'pureDirect':'optimizer',k);
          if(session!==this.session||!this.on)return;
          this.report('Request sent. Allow a moment for status to refresh.');
          if(!target)return;
          this.scanLevels();
          if(this.eqIDs.includes(target)&&ok(this.home.states[target])){
            try{await this.call('homeassistant','update_entity',target);}
            catch{if(session===this.session)this.report('Setting sent. Waiting for the next status update.');}
          }
        }finally{if(session===this.session){this.changing=false;this.paint();}}
        return;
      }
      if(['less','more'].includes(cmd)&&!this.writing&&!this.changing){
        if(!/^[0-7]$/.test(k)||this.panel!==(k<4?'eq':'levels')||!this.dialog.open)return;
        // Never rely on the discovery cache for a write. Cancel if the entity
        // vanished, was replaced, or gained a second match since the last paint.
        const previous=this.eqIDs[+k];
        this.scanLevels();
        const reading=this.readLevel(+k);
        if(!reading||reading.id!==previous){this.paint();throw Error('Setting unavailable');}
        const {id,min,max,step}=reading, value=reading.value+(cmd==='less'?-step:+step);
        if(!(value>=min&&value<=max))throw Error('Outside receiver range');
        this.writing=true; this.paint();
        try{await this.call('number','set_value',id,{value});}
        finally{if(session===this.session){this.writing=false;this.paint();}}
      }
    }
    connectedCallback(){if(this.cfg&&this.home)this.hass=this.home;}
    disconnectedCallback(){this.invalidate();this.last=null;if(this.dialog.open)this.dialog.close();}
  }
  customElements.define(tag,SonyRemote);
  window.customCards=window.customCards||[];
  window.customCards.push({type:tag,name:'Sony STR-DN1080',description:'Receiver front panel, remote, equalizer and speaker levels.'});
})();
