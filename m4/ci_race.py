#!/usr/bin/env python3
"""CI adaptation of M4 race.py: regenerate only the declared workload subset.
The input manifest and complete ordered M4B1 frame digests are from the
previously verified Git 2.47.3 oracle captures, not a different Git oracle.
The exact same C sources and controls are required. No performance claims.
"""
import hashlib,json,os,random,re,subprocess,sys
from pathlib import Path
M2='450dd1c8b70f4a38baf6a857b140896f646f6496'
M3='9f854dccce44edad9171d25f2549f9d40d72fc5c'
ROOT=Path(__file__).resolve().parent
OUT=Path(sys.argv[1]).resolve()
PROJECT=Path(sys.argv[2]).resolve()
PREFIX=Path(sys.argv[3]).resolve()
OUT.mkdir(parents=True,exist_ok=True)
LIB=PREFIX/'lib'
CLANG=PREFIX/'bin/clang'
OMP=LIB/'libomp.so'
ARCHER=LIB/'libarcher.so'
THREADS=(1,2,4,8)
NULL=(1<<64)-1
EXPECT={
 'correctness':('ade715cd3620cbb581705081213c28b6ec667c5918f690be6ff0c4ec12941ea5','79776a1eed538c623e349839dfe15039bee9039d6776fd9cb651b46940ae022a',2,[14,15,16]),
 'skewed-100':('730557923b774c12c345642402d5a79ab38ad94c014a2dd8bfc69323779c2729','cff061efbc1f4c787949b06dd7a34d8a280ca74411a5d7310566a5ddff1d1c4b',1,[]),
 'real-10':('33addce4b58dbb687f7d8d153d1bc2d8c73e2b7b224fdf683db4dfd595629ffb','284a7b0df9c0c555805073921d63f8291823d4af1cec55e461d3a215e49157b3',1,[]),
 'task-10':('8ee811476d43e660f20734f2fe3889d882582b743c823e3bf1a370bce09bb3e0','f5055b60c44ed114820360564086781f11fd5535666e45b008cae38bd6b4ccc7',1,[])
}
HASHES={
 'src/file.c':'78ccc28385db861a0bb37abfc0e545b58f1ec71fb9e6b0166dbfa2340295e3af',
 'src/file.h':'c2ef7e052be359a18e0020636a1bb7050d3bade80515e4824c035366f19f6be2',
 'src/histogram_anchor.c':'c3672e628051706335c7ae31eeb2541a0d9f17ab5fc5daa1b088694ae1f5ef44',
 'src/histogram_anchor.h':'64267a2ca3b41663a9cbc559db9366a190ebdbde2d7aa5774e1a25a9f1d88c7a',
 'src/histogram_index.c':'7a1206e73c4df56949a1f1e4b05a3893310394c360f23e22334024816ff2a130',
 'src/histogram_index.h':'12ceca32b7b6db3d6731491e955bd3618d01e2eed1170f7baa925365dac7556d',
 'src/histogram_myers.c':'e5946ccc3f881be8cfa1cb0dc1a19b836bd940adb074e80b994cbd817dc29410',
 'src/histogram_myers.h':'52d3d00c82a3d7bd635f92b5e4da2490e4fb25c1531a2493f322a1f46d134957',
 'src/histogram_output.c':'0bb74a0402778258b1c5450a886841d923d7fb99696883b644f5564fb6691e67',
 'src/histogram_output.h':'f4b4ee11f9000562a969807b9035a456f6d91b1a1bd5df16f1f13d4fdd0d165c',
 'src/histogram_partition.c':'663c441079516d3496581f591a019b6bb5a32586fa6aca5dec0ff5165003debf',
 'src/histogram_partition.h':'15d9ae766e87f360ea338a34568ccc9a361e124c7fc1e889a72967efcf1d1549',
 'src/line_classes.c':'c0cd59a7bb41b2722b1e39657ede1127961426a99ca10d9581f70688eba2d1ef',
 'src/line_classes.h':'1d994cefb44b74b76b7e64c4c67032af41d66e09fc37600d7e375707a6acc9d8',
 'benchmarks/m4/batch.c':'86e09c4a07be49651edfce2c0a7bd493497f86696e85ad9e6de14f58aa74afb6',
 'benchmarks/m4/race_control.c':'cca39abdad97c33555a4b5effe72d375e87004bc9851f4eb629c5298d9377ef1'
}
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(name,obj):(OUT/name).write_text(json.dumps(obj,indent=2)+'\n')
def log(row):
    with (OUT/'results.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
def execute(args,tag,env=None):
    args=list(map(str,args))
    print(tag,flush=True)
    p=subprocess.run(args,capture_output=True,env=env,timeout=120)
    (OUT/(tag+'.stdout')).write_bytes(p.stdout)
    (OUT/(tag+'.stderr')).write_bytes(p.stderr)
    log(dict(tag=tag,argv=args,exit=p.returncode,stdout_sha256=sha(p.stdout),stderr_sha256=sha(p.stderr)))
    return p
def must(ok,msg):
    if not ok:raise RuntimeError(msg)
def gitshow(rev,path):
    return (ROOT/'revisions'/rev/path).read_bytes()
def fixtures():
    pairs={}
    def add(name,a,b):
        d=OUT/'fixtures'/name;d.mkdir(parents=True)
        p,q=d/'old.txt',d/'new.txt'
        if a is not None:p.write_bytes(a)
        if b is not None:q.write_bytes(b)
        pairs[name]=(p,q)
        return name
    def lines(x):return ('\n'.join(x)+'\n').encode()
    def synth(name,n,k):
        a=[f'int item_{k}_{i}(void) {{ return {i}; }}' for i in range(n)]
        b=a.copy()
        for i in range(5,n,max(7,n//8)):b[i]=f'int item_{k}_{i}(void) {{ return {i+100}; }}'
        return add(name,lines(a),lines(b))
    base=lines(['header','alpha','beta','omega'])
    edges=[add('same',base,base),add('empty_both',b'',b''),add('empty_insert',b'',base),add('empty_delete',base,b''),
        add('crlf',b'alpha\r\nbeta\r\n',b'alpha\r\ngamma\r\n'),add('eof',b'alpha\nbeta',b'alpha\ngamma'),
        add('repeat',lines(['{']*100+['unique old']+['}']*100),lines(['{']*100+['unique new']+['}']*100)),
        add('all_different',lines([f'a{i}' for i in range(128)]),lines([f'b{i}' for i in range(128)])),
        add('tie',lines(['A','X','B','X','C','X','D']),lines(['A','X','C','X','B','X','D']))]
    rng=random.Random(694202604)
    for alphabet in (4,16):
        a=[f'token_{rng.randrange(alphabet)}' for _ in range(2048)]
        b=a.copy()
        for i in range(0,len(b),70):b[i]=f'changed_{i}'
        edges.append(add(f'repeat_{alphabet}',lines(a),lines(b)))
    edges.append(synth('deep_sparse',2048,3333))
    u0=synth('uniform_0000',64,0);u1=synth('uniform_0001',64,1)
    skew=[synth(f'skewed_{k:04}',512 if k<50 else 32,k) for k in (*range(5),*range(50,145))]
    missing=add('missing',None,base);missing_new=add('missing_new',base,None);nul=add('binary',b'a\x00b',base)
    real=[add('real_'+Path(p).name,gitshow(M2,p),gitshow(M3,p)) for p in ('src/main.c','src/histogram_partition.c','src/histogram_partition.h')]
    task=[]
    for k in range(10):
        a=[f'int balanced_{k}_{i}(void) {{ return {i}; }}' for i in range(1400)]
        b=a.copy()
        for i in (*range(5,600,50),*range(805,1400,50)):b[i]=f'int balanced_{k}_{i}(void) {{ return {i+100}; }}'
        task.append(add(f'balanced_{k:02}',lines(a),lines(b)))
    batches={'correctness':edges+[u0,skew[0],missing,missing_new,nul,u1]+real,'skewed-100':skew,'real-10':[real[i%3] for i in range(10)],'task-10':task}
    evidence={}
    for n,ids in batches.items():
        meta=[[i,*[sha(p.read_bytes()) if p.is_file() else None for p in pairs[i]]] for i in ids]
        got=sha(json.dumps(meta,separators=(',',':')).encode())
        must(got==EXPECT[n][0],f'{n} input digest mismatch: {got}')
        evidence[n]={'input_manifest':meta,'input_digest':got,'expected_frame_digest':EXPECT[n][1],'exit':EXPECT[n][2]}
        (OUT/(n+'.tsv')).write_text(''.join(f'{pairs[i][0]}\t{pairs[i][1]}\n' for i in ids))
    dump('fixtures_and_expected.json',evidence)
    return batches
def main():
    dump('plan.json',dict(llvm='18.1.8',workloads=list(EXPECT),threads=THREADS,repeats=3,
         prior_correctness='verified/directly run',prior_asan_ubsan='verified/directly run',
         note='CI adaptation: exact workload input hashes and whole framed stdout hashes from prior Git 2.47.3 capture; no new oracle substitution',
         controls='positive exit 66 and race, negative exit 0 clean, both Archer startup required at 2/4/8',
         diagnostic_change='Attempt 2: Archer verbose=1 emits an 89-byte startup banner to stdout; complete frame suffix matched the exact oracle hash. Disable Archer stdout verbosity; retain OMP_TOOL_VERBOSE_INIT=stderr and require tool startup. No output normalization. Repeat all controls and workloads.'))
    must(CLANG.is_file() and OMP.is_file() and ARCHER.is_file(),'missing fixed toolchain')
    version=subprocess.check_output([CLANG,'--version']).decode()
    must(re.search(r'clang version 18\.1\.8\b',version),'incorrect clang version: '+version)
    env={k:v for k,v in os.environ.items() if not k.startswith(('OMP_','GOMP_','KMP_','ARCHER_','TSAN_','ASAN_','UBSAN_'))}
    env.update(LC_ALL='C',OMP_DYNAMIC='FALSE',OMP_MAX_ACTIVE_LEVELS='1',OMP_THREAD_LIMIT='8',OMP_PROC_BIND='FALSE',OMP_WAIT_POLICY='PASSIVE',OMP_TOOL='enabled',OMP_TOOL_LIBRARIES=str(ARCHER),OMP_TOOL_VERBOSE_INIT='stderr',LD_LIBRARY_PATH=str(LIB),ARCHER_OPTIONS='verbose=0',TSAN_OPTIONS='ignore_noninstrumented_modules=1:halt_on_error=1:exitcode=66')
    dump('toolchain.json',dict(version=version,clang_sha256=sha(CLANG.read_bytes()),libomp_sha256=sha(OMP.read_bytes()),libarcher_sha256=sha(ARCHER.read_bytes()),env={k:v for k,v in env.items() if k.startswith(('OMP_','TSAN_','ARCHER_','LD_LIBRARY_PATH'))}))
    src=OUT/'verified_src';src.mkdir()
    for path,want in HASHES.items():
        p=ROOT/path
        data=p.read_bytes() if p.is_file() else gitshow(M3,path)
        must(sha(data)==want,'source hash mismatch: '+path)
        (src/Path(path).name).write_bytes(data)
    dump('source_hashes.json',HASHES)
    batches=fixtures()
    flags=['-std=c11','-O2','-Wall','-Wextra','-Wpedantic','-O1','-g','-fsanitize=thread','-fno-omit-frame-pointer','-I'+str(LIB),'-L'+str(LIB),'-Wl,-rpath,'+str(LIB),'-fopenmp','-I'+str(src)]
    control=OUT/'race_control';exe=OUT/'tsan_omp'
    p=execute([CLANG,*flags,src/'race_control.c','-o',control],'build-control',env);must(p.returncode==0,'control compile failed')
    sources=['file.c','line_classes.c','histogram_index.c','histogram_anchor.c','histogram_partition.c','histogram_myers.c','histogram_output.c','batch.c']
    p=execute([CLANG,*flags,*[src/p for p in sources],'-o',exe],'build-app',env);must(p.returncode==0,'app compile failed')
    for binary in (control,exe):
        p=execute(['ldd',binary],binary.name+'-ldd',env)
        m=re.search(rb'libomp\.so[^ ]*\s*=>\s*(\S+)',p.stdout)
        must(p.returncode==0 and m and Path(m.group(1).decode()).resolve()==OMP.resolve(),'wrong libomp loaded')
    startup=rb'Tool was started|OMPT.*(initialized|activated)|Archer.*(enabled|initialized)'
    warning=rb'WARNING: ThreadSanitizer: data race'
    bad=rb'WARNING: ThreadSanitizer|FATAL: ThreadSanitizer|ERROR:'
    controls=[]
    for t in (2,4,8):
        for rep in range(3):
            for inject in (0,1):
                tag=f'control-{t}-{rep}-{inject}'
                p=execute([control,inject,t],tag,env)
                started=bool(re.search(startup,p.stderr,re.I));race=bool(re.search(warning,p.stderr))
                ok=started and ((p.returncode==66 and race) if inject else (p.returncode==0 and not re.search(bad,p.stderr) and f'actual={t} slots=9999,9999'.encode() in p.stdout))
                controls.append(dict(tag=tag,exit=p.returncode,archer_started=started,race=race,pass_=ok))
                dump('controls.json',controls);must(ok,tag+' failed; no application race interpretation')
    for name,ids in batches.items():
        for t in THREADS:
            for mode,cutoff in [('intra',64),('intra',1024),('intra',NULL),('static',1024),('dynamic',1024)]:
                for rep in range(3):
                    tag=f'{name}-{mode}-{t}-{cutoff}-{rep}'
                    p=execute([exe,mode,t,cutoff,OUT/(name+'.tsv'),'--diagnostics'],tag,env)
                    must(p.returncode==EXPECT[name][2] and sha(p.stdout)==EXPECT[name][1],tag+' exact frame or exit mismatch')
                    must(re.search(startup,p.stderr,re.I) and not re.search(bad,p.stderr),tag+' Archer startup or sanitizer failure')
                    timing=re.findall(rb'^M4TIMING count=(\d+) actual=(\d+) ',p.stderr,re.M)
                    must(timing==[(str(len(ids)).encode(),str(t).encode())],tag+' wrong team/count')
                    diags=re.findall(rb'^pair (\d+) status=(\d+) actual=(\d+) tasks=(\d+)$',p.stderr,re.M)
                    must(len(diags)==len(ids),tag+' missing diagnostics')
                    tasks=sum(int(d[3]) for d in diags)
                    for i,d in enumerate(diags):
                        must(int(d[0])==i and (int(d[2])==t if i not in EXPECT[name][3] or mode!='intra' else int(d[2])==0),tag+' wrong per-pair diagnostic')
                    must(not (mode=='intra' and cutoff==NULL and tasks),tag+' null task control failed')
                    must(not (name=='task-10' and mode=='intra' and cutoff!=NULL and tasks<=0),tag+' no explicit tasks')
                    log(dict(tag=tag,pass_=True,tasks=tasks))
    dump('status.json',dict(result='PASS',maturity='verified',provenance='directly run',controls=18,application_runs=240,caveat='dynamic clean tests do not prove unrestricted race freedom'))
try:main()
except Exception as e:
    dump('status.json',dict(result='BLOCKED',maturity='partially executed',provenance='directly observed',reason=str(e)))
    raise
