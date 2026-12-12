"""Re-sort the current report immediately on the fifth digit, including paste."""

import streamlit as st

_input = st.components.v2.component(
    "local_help_zip",
    html="""<label for="zip">Detroit ZIP code (optional)</label>
    <input type="text" id="zip" inputmode="numeric" autocomplete="postal-code"
           placeholder="Enter 5 digits to sort by distance" aria-describedby="tip">
    <div id="tip" role="status" aria-live="polite"></div>""",
    css="""
    label,input,#tip{font-family:var(--st-font,system-ui,sans-serif);color:#112f43}
    label{font-weight:600;font-size:16px;display:block;margin:0 0 7px}
    input{background:#fafcfc;border:1px solid #99acae;box-sizing:border-box;width:100%;
        border-radius:10px;font-size:17px;padding:12px 14px;min-height:48px}
    input:focus{outline:2px solid #006d5b;outline-offset:-2px}
    #tip:not(:empty){padding:7px 0 0;font-size:14px;color:#435d68}
    """,
    js=r"""export default function({parentElement:root, data, setStateValue}){
        const box = root.querySelector('input'), tip = root.querySelector('#tip');
        if (!box.dataset.ready) {
            box.value = data.initial;
            box.dataset.ready = 'yes';
            box.dataset.sent = box.value;
        }
        box.oninput = () => {
            box.value = box.value.replace(/\D/g,'').slice(0,5);
            const zip = box.value.length === 5 ? box.value : '';
            tip.textContent = !zip && box.value ? 'Type all 5 digits to see nearby offices.' : '';
            if (zip !== box.dataset.sent) {
                box.dataset.sent = zip;
                setStateValue('zip',zip);
            }
        };
    }""",
)


def choose_zip(initial):
    value = _input(
        key="local_help_zip", data={"initial": initial}, on_zip_change=lambda: None
    )
    return initial if value.zip is None else value.zip
