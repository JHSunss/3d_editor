"""Analyze the offline pilot exports in matched pairs. No network or participant identifiers.
Each CSV should contain the first run of a distinct operator; the exports cannot verify that.
All outcome fields are re-derived from the archived geometry, never trusted as ground truth.
"""
import csv,json,sys,argparse,gzip,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def require(v,reason):
    if not v:raise ValueError(reason)
def answers():
    design=json.loads((ROOT/'design/practice.json').read_bytes())['plan']
    wanted={(case,a,i)for case,a,i,k in design}
    source={}
    with gzip.open(ROOT/'results/cases.jsonl.gz','rt',encoding='utf8') as f:
        for line in f:
            row=json.loads(line)
            key=row['case'],row['arm'],row['id']
            if key in wanted:source[key]=row
    return [(source[case,a,i],fold)for case,a,i,fold in design]
def read(file,lookup):
    with file.open(encoding='utf-8-sig',newline='')as f:
        items=list(csv.DictReader(f))
    require(items,'空记录')
    form=items[0]['form'];require(form in ('A','B'),'只接受飞手盲测的甲乙题本')
    seen=set();out=[]
    for q in items:
        num=int(q['no']);require(0<num<=len(lookup) and num not in seen and q['form']==form,'题号重复、越界或题本不一致')
        seen.add(num);trial,flag=lookup[num-1]
        v='r7'if flag==int(form=='B')else 'r8b'
        require((q['version'],q['group'],q['source'],q['id'])==(v,trial['case'],trial['arm'],trial['id']),'版本或试题与当前题本不一致')
        menu=[trial['cards'][j-1] for j in trial['menus'][v]]
        choice=int(q['choice']);require(len(menu)==int(q['size']) and 0<=choice<=len(menu),'选项范围不符')
        selected=menu[choice-1] if choice else None
        offered=any(x['eligible'] for x in menu)
        correct=selected['eligible'] if selected else not offered
        accepted=bool(selected and selected['accepted'])
        valid=trial['n']>0
        hit=bool(accepted and selected['eligible']and selected['status']=='hit')
        risk=bool(accepted and valid and selected['status']=='wrong')
        require(q['correct']==str(int(correct)) and q['output']==str(int(accepted)),'记录与选项不一致')
        out.append(dict(form=form,case=num,kind=trial['case'] if valid else 'unsupported',version=v,choice=choice,has=offered,
              correct=correct,returned=accepted,wrong_choice_output=accepted and not correct,
              hit=hit if valid else None,over50=risk if valid else None))
    return out
def aggregate(paths):
    require(len(set(p.resolve()for p in paths))==len(paths),'同一文件重复传入')
    lookup=answers()
    trials=[read(p,lookup) for p in paths]
    pool=collections.defaultdict(list)
    for session in trials:
        for row in session:pool[row['case'],row['version']].append(row)
    summaries=[]
    for part in ('all_lattices','main','border','transfer','unsupported'):
        for k in ('correct','hit','wrong_choice_output','over50'):
            matched=[]
            for num in range(1,61):
                pair=[pool[num,v]for v in ('r7','r8b')]
                if not all(pair):continue
                kind=pair[0][0]['kind']
                if part=='all_lattices' and kind=='unsupported' or part!='all_lattices' and part!=kind:continue
                if pair[0][0][k]is None:continue
                matched.append([sum(x[k] for x in z)/len(z) for z in pair])
            if not matched:continue
            a,b=[100*sum(row[j]for row in matched)/len(matched)for j in (0,1)]
            summaries.append(dict(population=part,metric=k,paired_questions=len(matched),r7_pct=round(a,3),r8b_pct=round(b,3),delta_pp=round(b-a,3)))
    return summaries,trials
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('files',type=Path,nargs='+')
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    if args.out and (args.out.exists() or args.out.suffix.lower()!='.csv'):p.error('请指定尚未使用的 CSV 文件名')
    try:summaries,trials=aggregate(args.files)
    except (ValueError,KeyError,OSError,IndexError)as e:p.error(str(e))
    print('表格数',len(trials),'作答记录',sum(map(len,trials)))
    if not summaries:
        print('尚无两版都作答的相同题号。仅核对了记录，不计算版本差异。');return
    for x in summaries:print(x['population'],x['metric'],x['paired_questions'],'题  R7 %.2f%%  R8-B %.2f%%  差值 %+.2f 个百分点'%(x['r7_pct'],x['r8b_pct'],x['delta_pp']))
    if args.out:
        with args.out.open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(summaries[0]));w.writeheader();w.writerows(summaries)
    print('按相同题号配对，每题等权。结果描述当前人员和样本，不能推断现场发生率。')
if __name__=='__main__':main()
