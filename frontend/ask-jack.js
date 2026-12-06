(() => {
  const style = document.createElement('style');
  style.textContent = `
    #jack-fab {
      position: fixed;
      right: 20px;
      bottom: 20px;
      z-index: 9999;
      background: #1d5c3a;
      color: #fff;
      border: 1px solid #3ea36b;
      border-radius: 999px;
      padding: 14px 22px;
      font: 700 16px/1.25 system-ui, sans-serif;
      cursor: pointer;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    }
    #jack-fab:hover {
      background: #247148;
    }
    #jack-panel {
      position: fixed;
      right: 20px;
      bottom: 76px;
      z-index: 9999;
      width: min(380px, calc(100vw - 32px));
      height: 500px;
      background: #101e17;
      color: #eef5f0;
      border: 1px solid #2b4d3a;
      border-radius: 14px;
      display: none;
      flex-direction: column;
      box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);
      font-family: system-ui, sans-serif;
      overflow: hidden;
    }
    #jack-panel.open {
      display: flex;
    }
    #jack-header {
      padding: 12px 14px;
      background: #162b20;
      border-bottom: 1px solid #264534;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    #jack-header strong {
      font-size: 15px;
      display: block;
    }
    #jack-header span {
      font-size: 11px;
      color: #9ec5ae;
    }
    #jack-close {
      background: transparent;
      border: none;
      color: #b9d7c5;
      font-size: 18px;
      cursor: pointer;
    }
    #jack-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      padding: 8px 12px;
      border-bottom: 1px solid #1f392b;
      background: #12241b;
    }
    .jack-chip {
      background: #1c392a;
      color: #d6efe0;
      border: 1px solid #2f5e45;
      border-radius: 999px;
      padding: 5px 10px;
      font-size: 11px;
      cursor: pointer;
    }
    .jack-chip:hover {
      background: #274f3a;
    }
    #jack-log {
      flex: 1;
      overflow-y: auto;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .jack-msg {
      padding: 9px 12px;
      border-radius: 10px;
      font-size: 13px;
      line-height: 1.45;
      white-space: pre-wrap;
      max-width: 90%;
    }
    .jack-msg.user {
      align-self: flex-end;
      background: #255f40;
      color: #fff;
    }
    .jack-msg.bot {
      align-self: flex-start;
      background: #1a2f24;
      border: 1px solid #2a4938;
    }
    .jack-meta {
      font-size: 10px;
      color: #8db99f;
      margin-top: 6px;
    }
    #jack-form {
      display: flex;
      gap: 8px;
      padding: 10px;
      border-top: 1px solid #264534;
      background: #14261d;
    }
    #jack-input {
      flex: 1;
      background: #0d1812;
      color: #eef5f0;
      border: 1px solid #2d513e;
      border-radius: 8px;
      padding: 8px 10px;
      font-size: 13px;
    }
    #jack-send {
      background: #237449;
      color: #fff;
      border: none;
      border-radius: 8px;
      padding: 8px 14px;
      font-weight: 600;
      cursor: pointer;
    }
  `;
  document.head.appendChild(style);

  const fab = document.createElement('button');
  fab.id = 'jack-fab';
  fab.textContent = 'Ask Jack';

  const panel = document.createElement('div');
  panel.id = 'jack-panel';
  panel.innerHTML = `
    <div id="jack-header">
      <div><strong>Ask Jack</strong><span>Your personal Mastra card-game coach</span></div>
      <button id="jack-close" aria-label="Close">&times;</button>
    </div>
    <div id="jack-chips">
      <button class="jack-chip" type="button">Why do I keep losing at Spades?</button>
      <button class="jack-chip" type="button">Teach me Euchre</button>
      <button class="jack-chip" type="button">Analyze my progress</button>
      <button class="jack-chip" type="button">Explain PBM</button>
    </div>
    <div id="jack-log"></div>
    <form id="jack-form">
      <input id="jack-input" type="text" placeholder="Ask Jack about strategy, rules, or progress..." autocomplete="off" />
      <button id="jack-send" type="submit">Send</button>
    </form>
  `;

  document.body.appendChild(fab);
  document.body.appendChild(panel);

  const log = panel.querySelector('#jack-log');
  const input = panel.querySelector('#jack-input');
  const form = panel.querySelector('#jack-form');
  const send = panel.querySelector('#jack-send');
  input.maxLength=1000;
  let conversation=[], pendingRequest=false, generation=0, topic=null;
  let owner=sessionStorage.getItem('jackAccountId')||'';

  function addMessage(text, role, meta) {
    const div = document.createElement('div');
    div.className = `jack-msg ${role}`;
    div.textContent = text;
    if (meta) {
      const m = document.createElement('div');
      m.className = 'jack-meta';
      m.textContent = meta;
      div.appendChild(m);
    }
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  addMessage(
    'Hey! I am Jack, your personal card-game coach. Ask me to analyze your past games, explain rules, or connect moves to Principle-Based Management.',
    'bot'
  );

  function detectPlayerContext() {
    const nameInput = document.querySelector('#name, input[name="name"], input[placeholder*="name" i]');
    const gameSelect = document.querySelector('#game, select[name="game"]');
    return {
      playerName: (nameInput && nameInput.value.trim()) || 'Player',
      gameKind:
        gameSelect && ['spades', 'hearts', 'euchre', 'cheat'].includes(gameSelect.value)
          ? gameSelect.value
          : null,
    };
  }

  window.jackResetAssistant=()=>{
    generation++;pendingRequest=false;send.disabled=false;conversation=[];topic=null;owner=sessionStorage.getItem('jackAccountId')||'';
    window.jackClearReplyAudio?.();log.replaceChildren();addMessage('Ask me about your gameplay, learning goals, strategy or PBM.','bot');input.value='';
  };
  window.jackOpenAssistant=(question,game)=>{
    if((sessionStorage.getItem('jackAccountId')||'')!==owner)window.jackResetAssistant();
    topic=game||null;panel.classList.add('open');if(question)input.value=question;input.focus();
  };
  async function sendQuestion(question) {
    const text = question.trim();
    if((sessionStorage.getItem('jackAccountId')||'')!==owner)window.jackResetAssistant();
    if (!text||pendingRequest||text.length>1000) return;
    if(typeof state!=='undefined'&&state?.ranked&&state.game&&!state.game.finished){addMessage('Ask Jack is paused during ranked matches. Coaching returns after the match.','bot');return;}
    pendingRequest=true;send.disabled=true;const requestGeneration=generation;
    addMessage(text, 'user');
    const pending = addMessage('Jack is checking your stats and coaching tools...', 'bot');
    const ctx = detectPlayerContext();

    try {
      const res = await fetch((window.DECK_API||'').replace(/\/$/,'')+'/api/ask-jack', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          playerName: ctx.playerName,
          gameKind: topic || (typeof state!=='undefined' && state?.kind) || ctx.gameKind,
          conversation: conversation.slice(-8),
          ...(!topic && typeof state!=='undefined' && state?.game && typeof session!=='undefined' &&
              session?.code===state.code && typeof ws!=='undefined' && ws?.readyState===WebSocket.OPEN
            ? {code:session.code,token:session.token} : {}),
        }),
      });
      const data = await res.json();
      if(requestGeneration!==generation)return;
      if(!res.ok)throw new Error(data.detail||'Jack could not answer.');
      pending.remove();
      const toolLabel =
        data.toolsUsed && data.toolsUsed.length
          ? `Tools used: ${data.toolsUsed.join(', ')} · ${data.source}`
          : data.source || 'Ask Jack';
      const reply=addMessage(data.reply || 'No response returned.', 'bot', toolLabel);
      if(data.source!=='Unavailable'&&data.reply)conversation=[...conversation,{role:'user',text},{role:'assistant',text:data.reply.slice(0,1600)}].slice(-8);
      if(data.voiceId && window.jackReplyAudio){
        const listen=document.createElement('button');
        listen.type='button';
        listen.textContent='Listen';
        listen.setAttribute('aria-label','Listen to Jack’s reply');
        reply.append(listen);
        window.jackReplyAudio(listen,data.voiceId,data.reply);
      }
    } catch (err) {
      if(requestGeneration===generation){pending.remove();addMessage(err.message||'Could not reach Jack right now.', 'bot');}
    } finally {if(requestGeneration===generation){pendingRequest=false;send.disabled=false;}}
  }

  fab.addEventListener('click', () => {
    if(panel.classList.contains('open'))panel.classList.remove('open');else window.jackOpenAssistant();
  });

  panel.querySelector('#jack-close').addEventListener('click', () => {
    panel.classList.remove('open');
  });

  panel.querySelectorAll('.jack-chip').forEach((btn) =>
    btn.addEventListener('click', () => sendQuestion(btn.textContent))
  );

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    if(pendingRequest)return;
    const q = input.value;
    input.value = '';
    sendQuestion(q);
  });
})();
