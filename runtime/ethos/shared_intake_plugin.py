"""Template for a per-desk Hermes tool. Generic filesystem and external tools are not exposed."""
import json, os, re, tempfile
from pathlib import Path
PIN = None
LIMIT = 131072

class DeskFiles:
    def __init__(self, scope, regular, block, root, generation):
        self.scope, self.regular, self.block = scope, regular, block
        self.root, self.key = Path(root), generation
        self.name = 'desk_files_' + generation
        self._sid = None  # Once confirmed, ignore unrelated owner calls without touching the disk.

    def row(self):
        # Validate parent chains before opening receipts; no ambient profile or model-supplied IDs.
        self.scope(self.root, 'local-'+'0'*64)._chain(('.start',))
        def record(path, limit):
            self.regular(path)
            with path.open('rb') as f: raw=f.read(limit+1)
            if len(raw)>limit: raise ValueError('oversized receipt')
            return json.loads(raw)
        key = record(self.root/'.start/shared-intake.json',8192)
        if key != {'schema':'agent-desk.shared-intake.v1','key':self.key,'desk':os.path.normcase(str(self.root))}:
            raise ValueError('changed desk')
        row=record(self.root/'role-bindings.json',65536)['roles']['intake']; sid=row['session_id']
        if (not re.fullmatch(r'local-[0-9a-f]{64}',sid) or row['profile']!='default'
                or row['route'] not in {f'agent:{p}:local:dm:{sid}' for p in ('main','default')}
                or os.path.normcase(os.path.normpath(row['cwd']))!=os.path.normcase(str(self.root/'roles/intake'))):
            raise ValueError('changed native identity')
        if self._sid and self._sid != sid: raise ValueError('desk session changed; repair enrollment')
        self._sid = sid
        return row

    def hook(self, *, session_id='', conversation_id='', tool_name='', **_):
        own = tool_name == self.name
        if self._sid and not own:
            if self._sid in (session_id,conversation_id): return self.block('Intake has only its desk tool')
            return None
        if not own and not (session_id or conversation_id): return None
        try:
            sid = self.row()['session_id']
            if sid not in (session_id,conversation_id) and not own: return None
            if not (own and session_id==sid and conversation_id in ('',None,sid)):
                return self.block('not an authorized desk Intake operation')
        except Exception:
            # Other owner chats remain untouched; the only granted Intake tool checks itself, too.
            return self.block('desk enrollment cannot be verified') if own else None
        return None

    def handle(self,args,**_):
        try:
            from gateway.session_context import bound_session_env
            from tools.approval_context import _approval_session_id
            dispatch_id, bound_id = _approval_session_id.get(),bound_session_env('HERMES_SESSION_ID')
            if dispatch_id and bound_id and dispatch_id!=bound_id: raise ValueError('conflicting identity')
            return self.execute(args,dispatch_id or bound_id,bound_session_env('HERMES_SESSION_KEY'))
        except Exception:
            return json.dumps({'error':'Desk file request denied: verify the session, path and Run switch.'})

    def execute(self,args,sid,route=''):
        row=self.row()
        if sid!=row['session_id'] or (route and route!=row['route']): raise ValueError('wrong native session')
        if not isinstance(args,dict) or set(args)-{'op','path','text','offset'}: raise ValueError('bad arguments')
        op,raw=args['op'],args['path']
        if not isinstance(raw,str) or not raw or (Path(raw).anchor and not Path(raw).is_absolute()): raise ValueError('bad path')
        policy=self.scope(self.root,sid); path,parts=policy._path(str(self.root/raw))
        offset=args.get('offset',0)
        if type(offset) is not int or not 0<=offset<=2**31: raise ValueError('bad offset')
        call={'read':'read_file','list':'search_files','write':'write_file'}[op]
        data={'path':str(path)}
        if op=='list': data.update(target='files',pattern='*')
        if op=='write':
            content=args['text']
            if not isinstance(content,str) or len(content.encode('utf-8'))>LIMIT: raise ValueError('bounded write required')
            data['content']=content
        if policy(tool_name=call,args=data,session_id=sid) is not None: raise ValueError('outside scope or stopped')
        if op=='list':
            names=sorted(p.name for p in path.iterdir())
            return json.dumps({'entries':names[offset:offset+200],'more':len(names)>offset+200})
        if op=='read':
            with path.open('rb') as stream:
                stream.seek(offset);raw=stream.read(LIMIT+1)
            return json.dumps({'text':raw[:LIMIT].decode('utf-8',errors='replace'),'nextByte':offset+LIMIT if len(raw)>LIMIT else None})
        path.parent.mkdir(exist_ok=True,parents=True);policy._chain(parts[:-1])
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,prefix='.writing-',delete=False) as out:
            tmp=Path(out.name)
            try:
                out.write(content);out.flush();os.fsync(out.fileno());out.close()
                if policy(tool_name=call,args=data,session_id=sid) is not None: raise ValueError('desk changed')
                os.replace(tmp,path)
            finally:
                out.close();tmp.unlink(missing_ok=True)
        return json.dumps({'written':True})

def register_desk(ctx, scope, regular, block):
    desk=DeskFiles(scope,regular,block,*PIN)
    description='Read captured inbox or objectives; list desk folders; write work orders or review notes. Paths start at the desk. No shell or external send.'
    schema={'name':desk.name,'description':description,'parameters':{'type':'object','required':['op','path'],
        'properties':{'op':{'type':'string','enum':['list','read','write']},'path':{'type':'string'},
        'text':{'type':'string'},'offset':{'type':'integer','minimum':0}},'additionalProperties':False}}
    ctx.register_tool(name=desk.name,toolset=desk.name,schema=schema,handler=desk.handle,description=description)
    ctx.register_hook('pre_tool_call',desk.hook)
