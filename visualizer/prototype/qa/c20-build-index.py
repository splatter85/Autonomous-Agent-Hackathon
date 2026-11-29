"""Create navigable C20 evidence pages from source-pinned recorded outputs."""
import argparse,html,json,pathlib,collections,os
P=pathlib.Path(__file__).resolve().parents[1];E=P/"evidence"/"c20"
NAMES={"aureus":"C-3PO","nexus":"Sonny","atlas":"Atlas","pixel":"Pixel"}
STYLE="body{font:16px/1.5 system-ui,sans-serif;background:#f7f5f0;color:#20342e;max-width:1180px;margin:28px auto;padding:0 20px}a{color:#186e70}nav{display:flex;gap:16px;flex-wrap:wrap}h1,h2,h3{line-height:1.2}section{padding:20px;background:white;border:1px solid #d6ded8;border-radius:12px;margin:24px 0}video{width:100%;background:#172027}img{max-width:100%;height:auto}summary{cursor:pointer;font-weight:650;padding:12px}small{color:#50665f}li{margin:6px 0}code{word-break:break-all}"
def esc(x):return html.escape(str(x),quote=True)
SCRIPT = """<script>function reveal(){const target=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(target&&target.tagName==="DETAILS"){target.open=true;target.scrollIntoView({block:"start"});}}addEventListener("hashchange",reveal);addEventListener("DOMContentLoaded",reveal);</script>"""
def doc(title,body):return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(title)+'</title><style>'+STYLE+'</style><body>'+body+SCRIPT+'</body></html>'
def rel(path,base):return os.path.relpath(path,base).replace("\\","/")
D=E/"robots";D.mkdir(parents=True,exist_ok=True)
index_rows=[]
source_counts=collections.Counter()
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--candidate-dir",default="candidate-4-qualified")
args=parser.parse_args()
FINAL=json.loads((E/"integration"/args.candidate_dir/"source-manifest.json").read_text(encoding="utf8"))["candidate_commit"]
for robot,name in NAMES.items():
    cases=sorted((E/"visual"/"decoded").glob(robot+"-*"))
    body='<p><small>Qualified release <code>'+esc(FINAL)+'</code>. Work recordings below retain their actual capture source; the final delta affects the separately reviewed party blower only.</small></p><nav><a href="../index.html">C20 index</a>'+''.join('<a href="'+r+'.html">'+esc(n)+'</a>' for r,n in NAMES.items())+'</nav><h1>'+esc(name)+' — recorded physical handling</h1><p>Actual Chrome recordings at normal speed, decoded chronological frames and corresponding state timestamps. Numerical contact checks, independent visual review and owner acceptance are separate.</p>'
    body+='<p><a href="../visual/blower-native-comparison-49c/'+robot+'-press.jpg">Final blower before/after</a> &middot; <a href="../visual/blower-native-comparison-49c/'+robot+'-release.jpg">Release and Stop</a> &middot; <a href="../visual/blower-native-final-49c/'+robot+'/workshop.webm">Final blower native movie</a></p>'
    md=['# '+name+' — C20 visual evidence','','[C20 index](../README.md) · [Local evidence page]('+robot+'.html)','','Qualified release: '+FINAL+'. Listed work recordings retain their actual native-time capture revisions. Controlled supplements are separately labeled.','','[Exact twenty owner phases](../../../work-notes/c20-visual-owner-phases.md) · [Final blower before/after](../visual/blower-native-comparison-49c/'+robot+'-press.jpg) · [Final blower release](../visual/blower-native-comparison-49c/'+robot+'-release.jpg) · [Final blower video](../visual/blower-native-final-49c/'+robot+'/workshop.webm)']
    for case in cases:
        media=json.loads((case/"media.json").read_text(encoding="utf8"))
        source=E/"visual"/"extended-matrix"/case.name
        receipt=json.loads((source/"receipt.json").read_text(encoding="utf8"))
        cfg=receipt["config"];outcome=cfg["outcome"];source_counts[receipt["source"]]+=1
        title={"local":"Local completion","review":"Direct review","dispatch":"Completed dispatch","split":"Completed dispatch plus review note"}.get(outcome,outcome)+" · "+cfg["room"]+" · "+cfg["desk"]+"/"+cfg["tube"]
        video=rel(source/"workshop.webm",D);rec=rel(source/"receipt.json",D);frameslink=rel(case/"frames.json",D)
        overviews=sorted(case.glob("phases-*.jpg"));sequences=sorted(case.glob("sequence-*.jpg"))
        body+='<section id="'+esc(outcome)+'"><h2>'+esc(title)+'</h2><p><small>Runtime <code>'+esc(receipt["source"])+'</code> · Chrome '+esc(receipt["chrome"])+' · '+str(media["chronologicalShots"])+' sequential samples</small></p>'
        body+='<video controls muted preload="metadata" src="'+esc(video)+'"'+(' poster="'+esc(rel(overviews[0],D))+'"' if overviews else '')+'></video><p><a href="'+esc(video)+'">Normal-speed recording</a> · <a href="'+esc(rec)+'">Capture receipt</a> · <a href="'+esc(frameslink)+'">Frame timestamps and states</a></p><h3>Phase overviews</h3>'
        md+=['','## '+title,'','Runtime: '+receipt["source"]+'. Chrome '+receipt["chrome"]+'. Native clock. '+str(media["chronologicalShots"])+' sequential samples.','','[Normal-speed video]('+video+') · [Capture receipt]('+rec+') · [Frame timestamps and states]('+frameslink+')']
        for i,path in enumerate(overviews,1):
            src=rel(path,D);body+='<a href="'+esc(src)+'"><img loading="lazy" src="'+esc(src)+'" alt="'+esc(name+' '+outcome+' phase overview '+str(i))+'"></a>'
            md+=['','[Phase overview '+str(i)+']('+src+')']
        fulls=sorted(case.glob("full-*.jpg"))
        if fulls:
            body+='<h3>Native-resolution full scenes</h3><ul>'
            md+=['','### Native-resolution full scenes','']
            for photo in fulls:
                link=rel(photo,D)
                body+='<li><a href="'+esc(link)+'">'+esc(photo.stem.replace("full-","").title())+'</a></li>'
                md+=['- ['+photo.stem.replace("full-","").title()+']('+link+')']
            body+='</ul>'
        frames=json.loads((case/"frames.json").read_text(encoding="utf8"));groups=collections.OrderedDict()
        for frame in frames:groups.setdefault(frame["act"]+" / "+frame["phase"],set()).add(frame["sheet"])
        featured = {
            phase: sorted(sheets)[len(sheets) // 2]
            for phase, sheets in groups.items()
        }
        featured_sheets = set(featured.values())
        body+='<h3>Go to a phase</h3><ul>';md+=['','### Phase navigation','']
        for phase,sheets in groups.items():
            first=featured[phase];anchor=outcome+'-'+first.removesuffix('.jpg')
            body+='<li><a href="#'+esc(anchor)+'">'+esc(phase)+'</a> · '+str(len(sheets))+' sheet(s)</li>'
            md.append('- ['+phase+']('+rel(case/first,D)+')')
        body+='</ul><details><summary>Every chronological sheet</summary><ul>'+''.join('<li><a href="'+esc(rel(path,D))+'">'+esc(path.name)+'</a></li>' for path in sequences)+'</ul></details><h3>Selected chronological close-ups</h3><p>Read left to right, then top to bottom. The native video covers the entire outcome. The full-resolution archive includes the remaining sheets. Each tile pairs full-scene context with a native-resolution crop and labels video time, phase and held-object owner.</p>'
        for path in sequences:
            if path.name not in featured_sheets: continue
            src=rel(path,D);anchor=outcome+'-'+path.stem
            body+='<details id="'+esc(anchor)+'"><summary>'+esc(path.stem)+'</summary><a href="'+esc(src)+'"><img loading="lazy" src="'+esc(src)+'" alt="'+esc(name+' '+outcome+' '+path.stem)+'"></a></details>'
        body+='</section>'
    if not cases:body+='<p>Current native recordings are not indexed yet.</p>'
    (D/(robot+".html")).write_text(doc(name+" — C20 evidence",body),encoding="utf8")
    (D/(robot+".md")).write_text("\n".join(md)+"\n",encoding="utf8")
    index_rows.append((name,robot,len(cases)))
body='<h1>C20 qualification evidence</h1><p>Choose a robot to inspect its complete paper, pen and capsule handling. Native videos and sequential close-ups are distinct from controlled-clock supplements, numerical checks and owner acceptance.</p><nav>'+''.join('<a href="robots/'+r+'.html">'+esc(n)+'</a>' for n,r,_ in index_rows)+'</nav><section><h2>Qualification records</h2><ul>'
body=body.replace('<section><h2>Qualification records</h2>', '<section><h2>Source and recordings</h2><p>Frozen C20 candidate: <code>'+esc(FINAL)+'</code>. Each video retains its actual capture revision. Unchanged paths are carried forward with their original provenance.</p><ul>'+''.join('<li>'+str(count)+' native recordings at <code>'+esc(source)+'</code></li>' for source,count in sorted(source_counts.items()))+'</ul></section><section><h2>Qualification records</h2>')
for label,link in [("Evidence inventory", "README.md"), ("Consolidated checkpoint","../../work-notes/c20-closeout.md"),("Defects and dispositions","../../work-notes/c20-defect-register.md"),("Owner request reconciliation","../../work-notes/c20-owner-reconciliation.md"),("Visual report","../../work-notes/c20-visual-review.md"),("Runtime report","../../work-notes/c20-runtime-qualification.md"),("Audio and DJ report","../../work-notes/c20-audio-qualification.md")]:
    body+='<li><a href="'+esc(link)+'">'+esc(label)+'</a></li>'
body+='</ul></section><section><h2>Visual repairs and exact owner phases</h2><p><a href="../../work-notes/c20-visual-owner-phases.md">Twenty requested handling phases, all four outcomes</a> · <a href="visual/repair-calibration/c3po-before-after.jpg">C-3PO pinch before/after</a> · <a href="runtime/sonny-hat-calibration/fixed-head.jpg">Sonny crown transfer</a></p><p><a href="visual/blower-native-comparison-49c/all-four-final-native.jpg">Final native pump sequence: all four casts</a> · <a href="visual/blower-native-comparison-49c/receipt.json">Matched frame and raster receipt</a></p><ul>'+''.join('<li>'+esc(n)+': <a href="visual/blower-native-comparison-49c/'+r+'-press.jpg">Before/after pressure</a> · <a href="visual/blower-native-comparison-49c/'+r+'-release.jpg">Release and Stop</a> · <a href="visual/blower-native-final-49c/'+r+'/workshop.webm">Final normal-speed movie</a></li>' for n,r,_ in index_rows)+'</ul></section><section><h2>Scope</h2><p>Automated browser work uses installed Chrome on Splatter in isolated visible windows, with physical audio muted during measurement. Disposable fixture qualification does not establish live ETHOS integration. Character rights, owner visual and music acceptance, physical listening and fatigue remain open.</p></section>'
(E/"index.html").write_text(doc("C20 qualification evidence",body),encoding="utf8")
print(json.dumps([{"robot":n,"cases":c,"page":r+".html"} for n,r,c in index_rows],indent=2))
