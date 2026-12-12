"""An address autocomplete and free-text question share a single input."""

import streamlit as st

from agent.address import address_prefix, suggest_homes

# Input stays local while typing. Only a debounced address prefix can request a
# public lookup. Claude gets the complete question only after Continue.
_box = st.components.v2.component(
    "detroit_home_search",
    html="""
    <form autocomplete="off">
      <input type="text" maxlength="1500" aria-label="Question or Detroit address"
             aria-autocomplete="list" aria-controls="homes" aria-expanded="false"
             role="combobox" autocomplete="off" spellcheck="false"/>
      <div id="status" aria-live="polite"></div>
      <div id="homes" role="listbox" aria-label="Detroit residential addresses"></div>
      <button type="submit">Continue <span aria-hidden="true">→</span></button>
    </form>""",
    css="""
      form {margin:0;font-family:var(--st-font,system-ui,sans-serif);color:#112f43}
      input,button {font:inherit;box-sizing:border-box;width:100%;border-radius:10px}
      input {background:#fafcfc;color:#112f43;border:1px solid #99acae;
             font-size:17px;padding:14px 15px;min-height:52px}
      input:focus {outline:2px solid #006d5b;outline-offset:-2px}
      button {cursor:pointer;border:0;padding:13px 14px;min-height:48px;font-weight:600}
      [type=submit] {background:#006d5b;color:white;margin-top:12px;font-size:16px}
      [type=submit]:hover {background:#005747}
      [type=submit] span {font-weight:400;font-size:19px;margin-left:5px}
      #status:not(:empty) {padding:10px 2px 6px;font-size:14px;color:#425f69}
      #homes:not(:empty) {border:1px solid #b2cec7;border-radius:12px;overflow:hidden}
      [role=option] {display:flex;text-align:left;align-items:center;justify-content:space-between;
          line-height:1.35;border-radius:0;background:white;color:#183d4d;padding:10px 12px;
          font-size:16px;gap:12px;flex-wrap:wrap}
      [role=option]+[role=option] {border-top:1px solid #e2ece9}
      [role=option] small {font-size:13px;color:#476460;font-weight:450}
      [role=option]:hover,[role=option][aria-selected=true] {background:#e1f3eb;color:#005342}
      @media (max-width:510px) { [role=option] {gap:3px;font-size:15px} }
    """,
    js=r"""export default function({parentElement:root, data, setTriggerValue}) {
      const form=root.querySelector('form'), input=root.querySelector('input');
      const list=root.querySelector('#homes'), status=root.querySelector('#status');
      if (!input.dataset.ready) {
        input.value=data.initial || data.query || '';
        input.dataset.ready='1';
      }
      input.placeholder=data.placeholder;
      let active=-1;
      const clear=()=>{
        active=-1;
        list.replaceChildren();
        input.removeAttribute('aria-activedescendant');
        input.setAttribute('aria-expanded','false');
        status.textContent='';
      };
      const choose=id=>{
        clearTimeout(input.timer);
        clear();
        status.textContent='Opening the selected home…';
        setTriggerValue('picked',id);
      };
      form.onsubmit=e=>{
        e.preventDefault();
        if(active>=0 && list.children[active]) {list.children[active].click();return}
        clearTimeout(input.timer);
        setTriggerValue('submitted',input.value.trim());
      };
      input.oninput=()=>{
        delete input.dataset.dismissed;
        clearTimeout(input.timer);
        clear();
        const q=input.value.trim();
        if(!/^\d{1,6}(?:\s+[A-Za-z0-9 .,-]{1,80})?$/.test(q) || q.length<3) return;
        if(q===data.query && data.homes.length) {showMatches();return;}
        status.textContent='Looking for Detroit homes…';
        input.timer=setTimeout(()=>setTriggerValue('lookup',q),320);
      };
      input.onkeydown=e=>{
        if(e.key==='Escape') {clearTimeout(input.timer);input.dataset.dismissed=input.value.trim();clear();return;}
        if(!list.children.length || !['ArrowUp','ArrowDown'].includes(e.key)) return;
        e.preventDefault();
        const n=list.children.length;
        active=active<0 ? (e.key==='ArrowDown'?0:n-1) : (active+(e.key==='ArrowDown'?1:-1)+n)%n;
        for (const [i,option] of Array.from(list.children).entries()){
          option.setAttribute('aria-selected',String(i===active));
        }
        input.setAttribute('aria-activedescendant',list.children[active].id);
      };
      function showMatches() {
        clear();
        status.textContent=data.message;
        data.homes.forEach(({label,id},i)=>{
          let b=document.createElement('button');
          b.type='button'; b.id='home'+i; b.setAttribute('role','option');
          b.textContent=label;
          const extra=document.createElement('small');
          extra.textContent='Parcel '+id;
          b.append(extra);
          b.onclick=()=>choose(id);
          list.append(b);
        });
        input.setAttribute('aria-expanded',String(data.homes.length>0));
      }
      if(input.value.trim()===data.query && input.dataset.dismissed!==data.query) showMatches();
    }""",
)


def question_box(key, *, address_only=False, initial=""):
    state = st.session_state
    slot = key + "_search"

    def lookup():
        value = state[key]["lookup"]
        if not isinstance(value, str) or len(value) > 100:
            return
        results = []
        message = ""
        if address_prefix(value):
            try:
                results = suggest_homes(value)
                message = (
                    "Detroit parcel records · Select your home"
                    if results
                    else "No home found. Try a different street or add more letters."
                )
            except RuntimeError:
                message = (
                    "City records are unavailable. Please try again or upload a photo."
                )
        state[slot] = (value, results, message)
        state[slot + "_revision"] = state.get(slot + "_revision", 0) + 1

    query, homes, message = state.get(slot, ("", [], ""))
    event = _box(
        key=key,
        data={
            "query": query,
            "revision": state.get(slot + "_revision", 0),
            "initial": initial,
            "placeholder": "House number and street"
            if address_only
            else "Describe your tax question or type an address",
            "homes": [
                {"label": item["property_address"], "id": item["parcel_id"]}
                for item in homes
            ],
            "message": message,
        },
        on_lookup_change=lookup,
        on_picked_change=lambda: None,
        on_submitted_change=lambda: None,
    )
    chosen = next((dict(h) for h in homes if h["parcel_id"] == event.picked), None)
    return event.submitted, chosen
