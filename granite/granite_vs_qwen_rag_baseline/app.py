"""Separate Granite UI. Import/build does not launch a server."""
from runtime_environment import configure_environment,ROOT
configure_environment()
import argparse,copy,datetime,html,json,logging,threading,time,uuid
import gradio as gr
from rag_pipeline import RAGPipeline
from original_ui_assets import PREMIUM_CSS,LANDING_HTML,HEADER_HTML
TITLE='IBM Granite 4.0 Micro \u2014 RAG Baseline'

def build_ui(pipeline):
    lock=threading.Lock();active={}
    def respond(message,history,mode,request:gr.Request):
        started=time.perf_counter()
        text=str(message or '').strip();history=list(history or [])
        if not text:
            yield '',history,gr.update(interactive=True),gr.update(interactive=True);return
        prior=copy.deepcopy(history);token=threading.Event();session=request.session_hash
        with lock:
            old=active.get(session)
            if old:old.set()
            active[session]=token
        history.append({'role':'user','content':html.escape(text,quote=False)})
        yield '',history,gr.update(interactive=False),gr.update(interactive=False)
        try:
            record=pipeline.ask(text,history=prior,mode=mode,cancelled=token.is_set)
            if token.is_set():return
            elapsed=max(0.0,time.perf_counter()-started)
            duration='&lt;0.01 s' if elapsed<0.01 else f'{elapsed:.2f} s'
            answer=html.escape(record['result']['answer'],quote=False)
            history.append({'role':'assistant','content':answer+'\n\n<small class="processing-time">Processing time: '+duration+'</small>'})
            yield '',history,gr.update(interactive=True),gr.update(interactive=True)
        finally:
            with lock:
                if active.get(session) is token:active.pop(session,None)
    def reset(request:gr.Request):
        with lock:
            token=active.pop(request.session_hash,None)
            if token:token.set()
        return '',[],gr.update(interactive=True),gr.update(interactive=True)
    def toggle(is_open):
        next_open=not is_open
        return next_open,gr.update(visible=next_open),gr.update(visible=not next_open)
    with gr.Blocks(title=TITLE,analytics_enabled=False) as ui:
        is_open=gr.State(False)
        gr.HTML(LANDING_HTML)
        with gr.Column(visible=False,elem_id='premium-widget') as window:
            gr.HTML(HEADER_HTML)
            chat=gr.Chatbot(value=[],elem_id='premium-chat',show_label=False,height=350,sanitize_html=False)
            with gr.Row(elem_id='premium-input-row'):
                question=gr.Textbox(placeholder='Ask a question...',show_label=False,container=False,scale=8)
                send=gr.Button('\u27a4',elem_id='premium-send',variant='primary',scale=1)
            with gr.Row(elem_id='premium-actions'):
                clear=gr.Button('New conversation',size='sm')
                close=gr.Button('Minimize',size='sm')
            with gr.Accordion('Settings',open=False):
                mode=gr.Dropdown(choices=[('A - Original prompts','A'),('B - Grounding prompts','B')],value='A',label='Prompt mode')
        with gr.Column(visible=True,elem_id='premium-launcher') as launcher:
            open_chat=gr.Button('\u2726 Ask Toyota Assistant')
        open_chat.click(toggle,inputs=is_open,outputs=[is_open,window,launcher])
        close.click(toggle,inputs=is_open,outputs=[is_open,window,launcher])
        outputs=[question,chat,send,mode]
        click=send.click(respond,inputs=[question,chat,mode],outputs=outputs,concurrency_id='standalone-granite-rag',concurrency_limit=1,show_progress='hidden',trigger_mode='once')
        submit=question.submit(respond,inputs=[question,chat,mode],outputs=outputs,concurrency_id='standalone-granite-rag',concurrency_limit=1,show_progress='hidden',trigger_mode='once')
        clear.click(reset,inputs=[],outputs=outputs,cancels=[click,submit],queue=False)
    return ui
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manage-runtime',action='store_true');a=p.parse_args();runtime=None
    log=ROOT/'logs'/('application-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:6]+'.log');logging.basicConfig(filename=log,filemode='x',level=logging.INFO)
    try:
        if a.manage_runtime:
            from runtime_server import GraniteRuntime
            runtime=GraniteRuntime();runtime.start()
        pipeline=RAGPipeline();pipeline.adapter.metadata();ui=build_ui(pipeline);ui.queue(max_size=8,default_concurrency_limit=1)
        ui.launch(server_name='127.0.0.1',server_port=pipeline.config['ui_port'],share=False,inbrowser=False,enable_monitoring=False,css=PREMIUM_CSS)
    finally:
        if runtime:runtime.stop()
