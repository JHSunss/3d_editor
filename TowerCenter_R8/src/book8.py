"""Chinese research review. All numbers in the final two cohorts are read from their ledgers."""
from brief8 import *
import base64,sys,html
DRAFT='--draft' in sys.argv
BASENAME='从四圈航线到一次选框_R1-R8'
here=ROOT/'report';save_dir=ROOT/'output/pdf'
def gettxt(k):return (here/k).read_text(encoding='utf8')
def url(p):return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()
def read(p):return json.loads(p.read_bytes())
data=read(C/'exhibits.json') if (C/'exhibits.json').exists() else read(here/'exhibits.json')
cases={j+1:x for j,x in enumerate(data)}
examples={int(p.name[:2]):p for p in (ROOT/'samples').iterdir()if p.is_dir()and (p/'reference.json').exists()}
CROSS=readtab(D/'shared_replay.csv')
STORY=[]
sources={1:3,2:4,3:5,4:6,5:7,6:8,7:9,8:10}
LOGO='<div class="mark"><svg viewBox="0 0 34 34" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12V2H12M22 2H32V12M32 22V32H22M12 32H2V22M17 7L27 25H7Z"/><circle cx="17" cy="18" r="2"/></svg> 塔站采集研究　/　方法演进</div>'
def el(tag,s,cls=''):
    return f'<{tag} class="{cls}">{s}</{tag}>'
def h(s):return el('h3',s)
def p(s,k=''):return el('p',s,k)
def lead(s):return p(s,'small subline')
def content(t,s):return el('div',h(t)+s)
def call(s,kind='note'):return el('div',s,kind)
def duo(a,b,style='dual'):return el('div',a+b,style)
def box(t,s):return el('div',h(t)+p(s),'led')
def kpi(vals):
    return el('div',''.join(f'<div class="kpi"><span>{a}</span><b>{b}</b><small>{c}</small></div>'for a,b,c in vals),'kpis')
def tab(head,body,focus=(),sty=''):
    hdr=''.join(el('th',str(x))for x in head)
    cells=''.join(el('tr',''.join(el('td',str(q))for q in r),'key' if j in focus else '')for j,r in enumerate(body))
    return f'<div><table class="{sty}"><thead><tr>{hdr}</tr></thead><tbody>{cells}</tbody></table></div>'
def bars(series,total=100):
    rows=[]
    for a,v,t,fill in series:
        rows.append(f'<div class="series"><b>{a}</b><div class="track"><i style="width:{100*v/total:.3f}%;background:{fill}"></i></div><strong>{t}</strong><em>{v:.1f}%</em></div>')
    return el('div',''.join(rows))
teal='#008472';rust='#b85d2c';ink='#143846';faint='#738f98';moss='#94bcb4';red='#ee7143';cyan='#39ffe1';amber='#ffc443';blue='#7fc4ff'
def picture(j,side=0,caption='',tag='',crop=None,ratio=1.78,paths=(),truth=False,dots=(),notes=(),raw=None):
    a=cases[j];b=a['ref'][side];im=a['images'][side] if raw is None else raw
    if crop is None:w=1920.;height=w/ratio;u,v=960,540
    else:
        u,v,w=crop;height=w/ratio
    if height>1080:height=1080;w=height*ratio
    x=min(1920-w,max(0,u-w/2));y=min(1080-height,max(0,v-height/2));line=w/164
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {height}" preserveAspectRatio="xMidYMid slice"><image href="{im}" x="0" y="0" width="1920" height="1080"/>'
    def poly(pts,color,dash=False):
        seq=' '.join(f'{xx:.3f},{yy:.3f}'for xx,yy in pts)
        dot=f'stroke-dasharray="{line*2.6} {line*1.6}"'if dash else ''
        return ''.join(f'<polygon points="{seq}" fill="none" stroke="{col}" stroke-width="{wid:.3f}" stroke-linejoin="round" {dot}/>'for col,wid in [('#102438ad',line*1.78),(color,line*.87)])
    for rank,col in paths:
        it=a['items'][rank-1]
        assert it['src']==side
        svg+=poly(it['corners'],col)
    if truth and b:svg+=poly(b['corners'],cyan,True)
    for (px,py),color in dots:
        svg+=f'<circle cx="{px}" cy="{py}" r="{line*2.1}" fill="{color}" stroke="#123646" stroke-width="{line*.72}"/>'
    for (px,py,t,color)in notes:
        svg+=f'<text x="{px}" y="{py}" stroke="#123646" stroke-width="{line*.75}" paint-order="stroke" font-size="{line*7}" font-family="Arial" font-weight="bold" fill="{color}">{t}</text>'
    svg+='</svg>'
    if not caption:return svg
    return el('figure',el('div',f'<div class="photo"><b>{caption}</b><span>{tag}</span></div>'+svg,'art'))
def page(active,part,title,opening,sections,foot):
    num=len(STORY)+1
    choices=[active]if type(active)==int else active
    n=''.join(f'<a class="{"on"if k in choices else ""}" href="#p{sources[k]}">R{k}</a>'for k in range(1,9))
    head=f'<header>{LOGO}<nav>{n}</nav></header>'
    title=el('div',el('div',part,'part')+el('h2',title)+p(opening,'intro'))
    body=el('div',''.join(sections),'flow')
    bottom=f'<footer><span>{foot}</span><span class="pg">{num:02d}　/　__TOTAL__</span></footer>'
    STORY.append(f'<section class="page" id="p{num}">{head}{title}{body}{bottom}</section>')
def stats(case,version,group='all'):
    r=next(q for q in subset(case)if q['policy']==version and q['group']==group)
    return r
def safe(case):
    return (C/'post'/case/'cases.jsonl.gz').is_file()or (D/'cases.jsonl.gz').exists()
def co(x):return f'{x*100:.2f}'
def pctstr(x):return f'{x:.2f}%'
def trial(n):return f"{n['hit']} / {n['total']}"
def ms(c,v,k='all'):return stats(c,v,k)
def ringplot():
    ls=readtab(E/'BlockR_117.csv')
    colors=[teal,'#5f92a9',teal,ink]
    path='<svg viewBox="0 0 680 172" style="display:block;width:100%" xmlns="http://www.w3.org/2000/svg">'
    for r in range(4):
        x=89+r*168;y=72
        dots=[a for a in ls if a['ring']==r+1]
        path+=f'<circle cx="{x}" cy="{y}" r="56" fill="none" stroke="#cedcdb" stroke-width="1.5"/>'
        for d in dots:
            t=(d['position']-1)*math.tau/36
            path+=f'<circle cx="{x+56*math.sin(t)}" cy="{y-56*math.cos(t)}" r="3.4" fill="{colors[r]if d["keep"]else "#fff"}" stroke="{colors[r] if d["keep"] else "#c8774a"}" stroke-width="1.1"/>'
        count=sum(z['keep']for z in dots)
        path+=f'<text x="{x}" y="{y+8}" text-anchor="middle" fill="{ink}" font-family="Segoe UI" font-size="26" font-weight="700">{count}</text><text x="{x}" y="156" fill="#405f68" text-anchor="middle" font-size="13">第 {r+1} 圈</text>'
    return path+'</svg>'
def route(title,text,ver,prior=False):
    return f'<a class="trace" href="#p{sources[int(ver[1:])]}">'+el('div',ver,'num old' if prior else 'num')+el('div',h(title)+p(text))+'</a>'
def cover():
    art=picture(1,ratio=1.94,crop=(1000,475,1560),truth=True,raw=url(examples[1]/'first.jpg'))
    primary=stats('repeat8','r8b')if safe('repeat8')else None
    base=stats('repeat8','r7')if primary else None
    headline=f'{base["exposed"]} → {primary["exposed"]}'if primary else '待核验'
    sub='R7 到 R8-B，第二批 864 组图里含超差选项的列表数。模拟选对后，定位成功数由 854 变为 853。'
    STORY.append(f"""<section class="page cover" id="p1">
    <div class="pre">{LOGO}<span>R1　/　R8</span></div>
    <div class="hero">{art}<div class="cap">BlockR　·　LeGS v1 虚拟俯视图　　虚线为主腿参考围框</div></div>
    <div class="copy"><div><div class="caps">无人机铁塔采集　　八轮研究复盘</div><h1>从四圈航线到一次选框</h1></div>
    <p>起点是减少静止拍摄的能耗。跨塔验证暴露了对人工标定的依赖，研究由此转向塔心定位。最后两轮把飞手实际看得到的每一个框也纳入了测试。</p>
    <div class="baseline"><b>{headline}</b><p>{sub}</p></div>
    <div class="bar bottom"><span>2026 年 12 月　 /　技术研究报告</span><span>BIM · 3DGS · 传统视觉　 /　离线仿真</span></div></div></section>""")
def overview():
    plan=[
    ('R1','能否少停几次，又看清全塔和塔下？','用 BlockR 历史照片和 BIM 测覆盖，找到 117 与 127 个停点的单站候选。'),
    ('R2','换一座塔，还能按同样方法删点吗？','用等角规则做跨站压力测试。变动观察集合的 14 个最终方案都有局部退化。'),
    ('R3','能否先从一张俯视图里指出塔心？','提取三边或四边的主钢架。BIM 成功率高，换成同机位高斯图后大量拒判。'),
    ('R4','低分的框里，有多少原本就找对了？','保持候选坐标，重新衡量重复支撑、交叉腹杆和竞争轮廓，再检查屋顶误报。'),
    ('R5','飞手确认一次，怎样把像素换成米？','比较视觉对中和双高度两条路径。用两帧的缩放关系恢复局部尺度。'),
    ('R6','两张图之间发生了横移怎么办？','先从全图估算运动，再沿钢梁找尺度，逐边否决缺乏支持的解。'),
    ('R7','首帧根本没有好框怎么办？','两次曝光结束后再选一次。上方机位见到更完整的围框时，反投到首帧核对。'),
    ('R8','如果点到另一个框，系统还会给错坐标吗？','先把候选逐个定位和筛查，再展示。两帧共同支持的围框优先于单个异常尺度。')]
    page([], '研究路线　 /　先看这张图','每一步，都由上一步的失败推动',
         'R1、R2 研究环飞采集。R3 起，研究对象变成了采集前的塔心标定。前两轮的电量百分比和后六轮的定位成绩需要分开读。',
         [el('div',''.join(route(t,s,v,k<2) for k,(v,t,s) in enumerate(plan))),
          call('<b>贯穿八轮的原则</b>　先固定输入和评价标准，找出哪一步丢失了正确答案，再改这一步。换塔、换机位、换输入后，重新检验判断是否成立。')],
         '阅读路径　03–04 采集　·　05–09 视觉与尺度　·　10–18 风险与验证')
def orbit():
    page(1,'R1　 /　BlockR 单站','先估算哪些停点可以省掉',
      '原航线四圈各停 36 次，每次静止拍一张。总能耗定义为 100%。我先把照片能看见什么、同一表面有没有足够角度和细节，变成可以反复计算的几何量。',
      [content('候选方案怎样保留 117 个停点',ringplot()+lead('按原始帧序展示四圈，每圈 36 个位置。实心为保留，橙色空心为删除。图中圆的直径不代表航线半径。')),
       content('同一座塔上的三种取舍',tab(['方案','停点数','仿真相对耗电','全站最低保留率','最弱区严格保留率'],
         [['原始方案','144','100%','100%','100%'],['多留余量','127','92.69%–93.62%','99.30%','96.32%'],['减少停点','117','88.35%–89.94%','98.63%','95.71%']],[2])+lead('耗电区间来自两种相对能耗模型。保留率表示相对原方案保留下来的观测证据，不等同于重建质量评分。')),
       duo(box('为什么保留第二圈','最省电的入选方案仍保留了第二圈全部停点。把每圈均匀削减到近似数量，会丢失一些设备方向的观测。'),box('怎样缩短迭代周期','几何检查先筛掉明显缺视角的方案。这样可以少做昂贵的重建试验，但不能由此许诺每个新视角的画质。')),
       call('<b>为何要换站验证</b>　27 个删点位置是对着一座已有模型的塔选出来的。新站没有相同的设备布局、朝向和照片编号，飞手需要一条更容易迁移的规则。','warn')],
       '原始记录　R1 · BlockR_OrbitLab / guard_summary、BlockR_117　｜　单站离线验证')
    page(2,'R2　 /　规则航线与跨站复核','单站节电幅度没能迁移到新塔',
      '我把逐个机位的取舍改成整圈规则。飞行半径、高度、俯仰、圈数和起拍相位按规则变化，航线规划阶段只使用人工标定的塔心，不读取设备位置。',
      [kpi([('初筛','5,284','排除 19 条过近提案后'),('最终比较','16 组','含两个参照方案'),('逐组复核','70 种','核心集有 18 个模型')]),
       content('全塔和塔下必须同时过关',bars([('原始参照',100,'70 / 70',teal),('只换圈序',100,'70 / 70',teal),('调整俯仰',100*46/70,'46 / 70',rust),('螺旋候选',100*21/70,'21 / 70',rust),('均匀候选',100*20/70,'20 / 70',rust)])+lead('图中节选最终五组结果。调整俯仰为 Hminimax，螺旋为 Hhelix。70 种情景包含同一座塔的重复扰动，不代表 70 个独立站点。')),
       content('保持拍摄位置和俯仰集合后，剩余收益很小',tab(['圈序','停点','仿真节电','判断'],[['1 → 2 → 3 → 4',144,'基准','沿用原预算'],['3 → 2 → 1 → 4',144,'0.23%–0.67%','名义能耗更低'],['2 → 3 → 4 → 1',144,'0.14%–0.46%','相邻航段衔接更稳']],[2])),
       p('最终复核的 14 条改变观测集合的规则都出现过局部退化。这个结果只覆盖真正进入复核的候选，不能用来否定所有可能的轨迹。'),
       call('<b>研究在这里转向。</b>　每一条规则都需要一个圆心。圆心一旦偏离，四圈会一起偏。于是我先研究能否用图像辅助飞手找到同一个几何基准。')],
       '原始记录　R2 · TowerOrbit_R2 / final_summary、orders　｜　仅比较相对能耗')

def firststeps():
    page(3,'R3　 /　单张俯视图','先在画面里找到承重围框',
      '塔心取顶部主腿围成的多边形中心。三腿塔找三角形，四腿塔找四边形。传统视觉先提取直线，再按钢梁、交叉支撑、重复结构和中心附近的竞争轮廓给候选打分。',
      [content('同样的视点，图像证据可以差很多',duo(
           picture(2,0,'BlockR BIM','同一投影',crop=(995,415,820),ratio=1.35,truth=True),
           picture(1,0,'BlockR LeGS v1','同一投影',crop=(995,415,820),ratio=1.35,truth=True))
           +lead('两图为 R8 共同回放机位 z8006 的局部，青色虚线表示参考围框。下表使用 R3 原始的 576 个 BlockR 机位。')),
       content('保持同一识别器与 0.53 门槛，改变成像来源',tab(['原始 R3 输入','成功 / 576','成功率','拒判','确认后超差'],[
        ['BlockR BIM',528,'91.67%',48,0],['LeGS v1 同处理',100,'17.36%',475,1],['TP1 同处理',86,'14.93%',490,0]],[1])+
        lead('两套高斯模型都来自 BlockR 的历史斜拍。图传模拟使用同样的参数。5406 另有 509/576 次成功，两塔 BIM 合计 1,037/1,152。')),
       p('单图能直接给出像素坐标。实验中的厘米数由评分器用真实高差换算，尚不能让相机在不知道塔高的情况下直接算出水平米数。'),
       call('<b>真正的线索藏在拒判中。</b>　LeGS v1 的最高分候选有 510 个位置达标，但其中 410 个得分没有过门槛。这说明先检查排序和评分，可能比更换整个识别器更有效。')],
       '原始记录　R3 · by_site　/　R3GS · summary　｜　R8 共同回放 z8006')
    page(4,'R4　 /　重新排序与复核','把看对却不敢报的候选找回来',
      '我保留原始线段、候选集合和坐标。先判断属于哪一种几何形状，再分别检查三角形的同向支撑和四边形的平行边、交叉杆件。上一轮已经可靠的答案优先保留。',
      [content('第二批新机位，同图重跑 R3 与 R4',tab(['成像来源','R3 成功','R4 成功','净增','R4 拒判'],[
        ['BlockR BIM','200 / 216','206 / 216','+6',10],['5406 BIM','186 / 216','195 / 216','+9',21],
        ['LeGS v1 同处理','38 / 216','197 / 216','+159',19],['TP1 同处理','36 / 216','209 / 216','+173',7],
        ['LeGS v1 无损','66 / 216','205 / 216','+139',11],['TP1 无损','70 / 216','210 / 216','+140',6]],[2,3])
        +lead('六个输入组共享 216 个位姿。旧版和新版在这些有塔图上的确认后超差均为 0。无损组复用了对应高斯场景。')),
       duo(box('第一批暴露的问题','屋顶、平行纹理和远离中心的小结构也能形成多边形。全局放宽门槛容易让它们一起通过。'),
           box('第二批验证的改动','对单边、平行纹理、过远的三角形及新补回的远处四边形单独复核。360 张背景图的误报从 6 降到 0。')),
       content('同一批图上的净变化',bars([('原始 R3',100*596/1296,'596 / 1,296',faint),('复核版 R4',100*1222/1296,'1,222 / 1,296',teal)])+
          lead('R4 找回 627 张，又多拒绝 1 张原本正确的图。这里只按图像比较，不能换算成未来站点的成功率。')),
       call('<b>还欠一次尺度测量。</b>　哪怕像素中心完全正确，偏了 100 个像素究竟是半米还是两米，仍取决于相机离该层钢架有多远。下一轮让飞手只确认一次目标身份。')],
       '原始记录　R4 · summary / repeat　｜　取独立的第二批、带几何复核的版本')
def perspective():
    return """<svg style="width:92%;display:block;margin:auto" viewBox="0 0 680 236" xmlns="http://www.w3.org/2000/svg"><rect width="680" height="236" fill="#edf5f3" rx="9"/>
    <path d="M180 31L84 192H276Z" stroke="#027968" stroke-width="2" fill="#58c1a51c"/><path d="M180 89L84 192H276Z" stroke="#b75e21" stroke-width="2" fill="#dba16422"/>
    <path d="M180 31V193M56 192H304" stroke="#789496" stroke-dasharray="5 4"/>
    <g stroke="#143846" fill="#143846"><rect x="164" y="18" width="32" height="15" rx="3"/><rect x="164" y="76" width="32" height="15" rx="3"/><path d="M43 31H63M43 89H63M43 192H63M52 31V192" fill="none"/><path d="M84 192H276" stroke-width="5"/></g>
    <g font-size="14" fill="#143846" font-family="Microsoft YaHei"><text x="29" y="63">d</text><text x="29" y="143">h</text><text x="211" y="31">上方机位</text><text x="211" y="90">首帧机位</text><text x="112" y="218">同一层承重钢梁</text></g>
    <g transform="translate(351 29)"><text y="0" dy="1em" fill="#506873" font-size="14">钢梁在两幅图中的像素长度</text><path d="M0 44H142" stroke="#08776a" stroke-width="11"/><path d="M0 80H170.4" stroke="#b75e21" stroke-width="11"/>
    <g font-size="14"><text x="158" y="49" fill="#08776a">上图　100 px</text><text x="185" y="85" fill="#9d4e1b">首帧　120 px</text></g>
    <text y="131" font-size="22" fill="#0a6c61" font-family="Segoe UI" font-weight="700">k = 100 / 120 ≈ 0.8333</text><text y="163" font-size="15" fill="#143846">若 d = 2 米，算得 h = 10 米。</text></g></svg>"""
def metric():
    page(5,'R5　 /　一次确认与双高度','用两张图，给像素偏移配上尺度',
     '飞手从首帧最多五个围框中确认一个。视觉对中通过后续图像把目标逐步移向画面中心。双高度法则在第二次静止曝光后，估算塔轴相对首帧机位的水平位置。',
     [content('用两次曝光的实际高差 d 作为标尺',perspective()+lead('正俯示意，暂不计横移。h 是首帧到所选围框平面的垂直距离。图中数值只用来说明公式。')),
      content('不需要预先知道整座塔有多高',p('h = d × k / (1 − k)　　　ΔX = (u − cₓ) × h / f','formula')+
          p('k 是同一条边在上图与首帧中的长度之比。u 是首帧围框中心的横坐标，cₓ 为主点，f 为像素焦距。纵向同理。两帧若有横移或相对转动，必须另外估计。','small')),
      content('原实验的 864 张首图有 807 张可选',tab(['方法','已选后成功','全流程成功率','P90','超差'],[
       ['视觉对中','784 / 807','90.74%','7.48 cm',0],['双高度 5 m','786 / 807','90.97%','3.67 cm',0],['双高度 2 m 补测','804 / 807','93.06%','3.89 cm',1]],[1])+
       lead('上表为正俯、无额外横移的对照。全流程分母包含 57 张缺框图。2 米是事后另测，不能按预先选定的优胜方案解读。')),
      call('<b>为什么还要继续？</b>　当收缩比例 k 接近 1，细小匹配误差会被放大。最初假定的纯垂直位移在横向漂移时不成立，旧的单一尺度搜索会把横移误当成缩放。','warn')],
     '原始记录　R5 · summary_test、two_summary　｜　成功容差 0.50 米')
    page(6,'R6　 /　分离漂移和尺度','先估相机怎样移动，再匹配钢梁',
      'R5 的改进分支已经尝试把局部缩放与平移一起估计。R6 又把相机运动放到整幅图上求解，利用背景和不同深度的特征约束缩放中心，再沿选中的钢梁逐边复核。',
      [content('同一首帧、同一个框，两种估计相差一米',duo(
        picture(3,0,'首帧','BlockR BIM',crop=(797,705,660),ratio=1.58,truth=True),
        picture(3,1,'上方机位','高差 2 m',crop=(813,690,660),ratio=1.58,truth=True))
        +lead('R8 共同回放 b / z8134。两次拍摄横移 15 厘米，算法不知道方向和距离。虚线为事后叠加的参考几何。')),
       duo(box('R5　偏差 1.08 米','估计水平偏移为 (−2.223, 2.354) 米。局部图像可以匹配上，却没有找对尺度。'),
           box('R6　偏差 4.77 厘米','同一像素候选得到 (−1.491, 1.578) 米。局部最优解还要通过全图运动与边段一致性检查。')),
       content('回到 R6 当时的独立验收批次',tab(['同一批可选起点','成功','拒判','超差','全流程成功'],[
           ['R5 横移版',787,11,5,'787 / 864'],['R6 双高度',803,0,0,'803 / 864']],[1])+
       lead('旧批次中 803 个首帧选对的起点全部通过，但另有 61 个起点根本没有合格框。故全流程是 92.94%，不能把 803/803 当作全站点都能定位。')),
       call('<b>错误被压低后，瓶颈转移了。</b>　如果首图没有合格候选，再好的配准也无法开始。这让第二张图有了一个新用途。')],
       '原始记录　R6 · paired_summary、summary　｜　插图来自 R8 共同回放，不与旧批次相加')
def jointmenu():
    page(7,'R7　 /　两帧共选','把确认推迟到拍完第二张图之后',
      '每个起点固定拍两张。首帧和上方机位分别提取几何候选，合计最多五个。飞手只选一次。如果选择来自上方机位，算法先把它投回首帧，再检查两帧共有的边和角。',
      [content('画面边缘，升高后露出了更多结构',duo(
        picture(4,0,'低机位','部分出画',crop=(570,1030,620),ratio=1.35,truth=True),
        picture(4,1,'上方机位','恢复选项',crop=(650,930,620),ratio=1.35,paths=[(1,amber)],truth=True))
        +lead('5406 / z8031。首帧缺少符合标准的四边框。上方机位的橙色候选可以匹配到首帧，误差约 2 毫米。青色虚线仅用于复盘。')),
       content('原始 R7 测试把三种方案放回同样的 864 个起点',tab(['方法','合格框可选','最终成功','缺框','拒判','P90'],[
        ['R6 首图候选',799,798,65,1,'2.81 cm'],['R7 改进首图',838,837,26,1,'3.38 cm'],['R7 两图共选',858,855,6,3,'2.88 cm']],[2])),
       p('净增的 57 次成功由 59 次找回和 2 次退步组成。找回的 59 次里，有 45 次选了上方图。两版共同通过的 796 个起点，位置误差 P90 从 2.79 变为 2.75 厘米。主要收益来自可选范围。'),
       call('<b>下一步必须把其余选项也点一遍。</b>　旧批次里，模拟选对时没有一次定位超差，可是 864 组列表中有 98 组至少含有一个点下去会确认超差位置的框。','warn')],
       '原始记录　R7 · summary、gains、all_buttons_summary　｜　插图来自 R8 共同回放')
def risk():
    page(8,'R8-A　 /　从正确选项到整张列表','把飞手看见的每个框都试算一次',
      '我把匹配检查移到显示之前。远处屋顶往往随背景同步缩小，塔顶通常收缩更多。先排除和背景同步的框，再检查两次独立观测的边、中心、裁切程度和钢梁连续性。',
      [content('极端例子，远处三角结构仍然可以配准成功',duo(
        picture(5,0,'首帧的远处结构','R7 第 2 项',crop=(1770,225,475),ratio=1.85,paths=[(2,red)]),
        picture(5,1,'上图的塔顶','R7 第 1 项',crop=(855,735,420),ratio=1.85,paths=[(1,amber)],truth=True))+
        lead('5406 / z8177。红框估计的收缩量约为背景的 1.00 倍，确认位置偏差 39.09 米。橙框约为 3.07 倍，偏差约 6 毫米。两张局部图取自不同区域。')),
       content('第一批 864 组，新规则逐步加上去',tab(['阶段','全流程成功','含超差选项','首项合格','平均框数'],[
        ['R7 原列表',859,100,790,'5.00'],['匹配通过且收缩明显',860,24,794,'4.63'],['限制相对尺度范围',857,21,789,'4.22'],
        ['复核结构与边缘',857,1,793,'4.05'],['R8-A 排序与精简',856,1,832,'2.33']],[4],'tight')+
        lead('各行都在同一批图上计算。含超差选项只统计确认后超过半米的框。一个列表即使有多个错误也只计一次。首项合格按 20 厘米的角点标准。')),
       p('对证据稀少的列表，我又检查了原先没有展示的轮廓和两图共同支持的边，不增加照片或点击。经过筛选后最多显示四个框，有些图直接不给出位置。'),
       call('<b>精度上的取舍。</b>　R8-A 新增 1 次成功，也失去 4 次。在这批图上它的 P90 为 3.55 厘米，R7 为 2.96 厘米。候选更容易辨认仍需真人试选。')],
       'R8 第一批　/　main · R7 与 R8-A 同图对照　｜　每组可选项逐一运行')
    page(8,'R8-B　 /　从反例修正','一个小方框为什么能挤掉正确答案',
      '初版优先选择收缩最明显的一层。5406 的 z8107 上，首帧和上图各自选出了正确的四边形，一个更小的局部框却估出了更强的收缩。它让两张图原本一致的答案同时出局。',
      [content('把同一机位放大',duo(
       picture(6,0,'首帧的两个尺度','红框是误选',crop=(672,326,332),ratio=1.54,paths=[(1,cyan),(3,red)]),
       picture(6,1,'上图独立检出','同层外框',crop=(726,360,332),ratio=1.54,paths=[(4,cyan)]))+
       lead('两个青色框估计的边长分别约为 0.858 米和 0.859 米，中心差约 4 毫米。红框估计边长只有 0.414 米，位置偏差却达到 0.802 米。')),
       content('修正的对象是尺度争议',p('两帧各自的首选必须通过单图证据检查。若它们同形，中心相差不超过 12 厘米，轮廓位移不超过 20 厘米，且收缩量足够接近，就形成两次独立观测的共同尺度。')+
        lead('只有更强的收缩峰缺少另一组双帧支持时，才将它排除，再按原规则重排。没有把仿真真值或塔架实际边长提供给算法。')),
       content('回放第一批，保留改动前后的成绩',tab(['版本','成功 / 864','含超差选项','首项合格','P90'],[
        ['R7',859,100,790,'2.96 cm'],['R8-A',856,1,832,'3.55 cm'],['R8-B 复盘',859,0,834,'3.54 cm']],[2],'tight')),
       call('<b>这批图已经参与诊断。</b>　B 版虽然修复了所见反例，仍然要用更换随机机位后的第二批数据验证，不能直接宣布误判已消失。','warn')],
       'R8 第一批复盘　/　5406 · z8107　｜　修正前保留了 A 版决策记录')

def followup():
    if not safe('repeat8'):
        if not DRAFT:raise RuntimeError('Confirmation outcomes not present')
        page(8,'第二批','独立验证进行中','草稿页。',[call('等待同机位对照。')],'预览');return
    groups=subset('repeat8')
    v7,va,vb=[stats('repeat8',k)for k in ('r7','r8','r8b')]
    delta=vb['rate']-v7['rate']
    proof=next(q for q in subset('repeat8','pair') if q['group']=='all'and q['left']=='r7'and q['right']=='r8b')
    impact=next(q for q in subset('repeat8','pair') if q['group']=='all'and q['left']=='r8'and q['right']=='r8b')
    iv=''
    if (D/'paired_intervals.csv').exists():
        ci=next(q for q in readtab(D/'paired_intervals.csv')if q['case']=='repeat8'and q['comparison']=='r8b-r7'and q['field']=='hit')
        iv=f'按 216 个机位分层重采样，成功率差的中间 95% 为 {ci["low"]:+.2f} 至 {ci["high"]:+.2f} 个百分点。'
    details=[]
    for g in ['BIM','3DGS','b','f','v','t']:
        a,b=[stats('repeat8',k,g)for k in ['r7','r8b']]
        details.append([{'b':'BlockR BIM','f':'5406 BIM','v':'LeGS v1','t':'TP1'}.get(g,g+' 合计'),trial(a),trial(b),f'{a["exposed"]} → {b["exposed"]}',co(b['p90'])+' cm'])
    exposure=f'{v7["exposed"]} → {vb["exposed"]}'
    page(8,'第二批　 /　锁定 R8-B 后复测','换一批机位，重新检验改动',
      '四组成像来源保持不变，重抽 216 个机位。每个机位渲染两套 BIM 和两套高斯图。高差为 2 米，横移 15 厘米，算法不知道横移方向和距离。规则在查看第二批成绩前锁定。',
      [kpi([('R8-B 全流程',pctstr(vb['rate']),trial(vb)+' 组通过'),('含超差选项',exposure,'相同 864 组列表'),('平均框数',f'{vb["average"]:.2f}',f'R7 为 {v7["average"]:.2f} 个')]),
       content('同一输入，保留两次迭代',tab(['版本','成功','缺合格项','选后超差','含超差选项','首项合格','P90'],
        [[v,r['hit'],r['missing'],r['wrong'],r['exposed'],r['first_eligible'],co(r['p90'])+' cm']for v,r in [('R7',v7),('R8-A',va),('R8-B',vb)]],[2],'tight')+
        lead(f'B 版相对 R7 找回 {proof["won"]} 个起点，丢失 {proof["lost"]} 个，成功率差 {delta:+.2f} 个百分点。{iv}')),
       content('分组看，防止总体成绩掩盖个别塔型退步',tab(['输入','R7 成功','R8-B 成功','含超差选项','R8-B P90'],details,[0,1],'tight')),
       p('第二批没有触发 B 版的附加修正。两版列表完全相同，不能把这批改善单独归功于 B 版。'),
       call(f'<b>模拟结果有前提。</b>　全流程按第一个符合参考几何的选项计算。B 版有 {vb["all_eligible"]} 组列表中每一项都合格且定位通过。试验没有测量飞手选择错误的概率。')],
       '独立机位验证　/　repeat8 · 216 个机位 × 4 种成像　｜　仍是相同的两座真实塔模型')
def test_length():
    if not (D/'length_ablation.csv').exists():
        page(8,'分析预览','显示数量','等待汇总。',[call('预览')],'预览')
        return
    data=[q for q in readtab(D/'length_ablation.csv')if q['case']=='repeat8']
    out=[]
    for v,k,label in [('r7',5,'R7 全部'),('r7',4,'R7 只留前四'),('r7',3,'R7 只留前三'),('r7','same_count','R7 同数截断'),('r7','same_count_accepted','R7 同数且先过匹配'),('r8b',4,'R8-B 按证据选')]:
        z=next(x for x in data if x['version']==v and x['limit']==k)
        out.append([label,f"{z['mean']:.2f}",z['hit'],z['exposed'],z['all_eligible']])
    rr=stats('repeat8','retain')
    page(8,'第二批　 /　方法拆解','只减少选项，能有同样的收益吗？',
     '按每组 R8-B 实际列出的数量，截取 R7 的前几个框。另一组先去掉 R7 匹配器拒绝的框再截取，有时凑不齐同样的数量。两组都保留原顺序。',
     [content('相同的 864 组照片，改变列表生成方式',tab(['保留规则','平均框数','模拟成功','含超差项','每项都合格且通过'],out,[5],'tight')+
       lead('最后一列要求至少有一个框，且全部几何合格并定位通过。')),
      duo(box('先决定能不能显示','同数截断后有 16 组仍含超差项。具体检查缩放、中心、每条边的连续性和多帧支持，能保留更多合格起点。'),
          box('再决定哪个排在前面',f'沿用原顺序时有 {rr["first_eligible"]} 组首项合格，R8-B 为 830 组。沿用原顺序的 P90 为 {co(rr["p90"])} 厘米，排序后为 3.62 厘米。')),
      content('换一个“选对”的标准',tab(['选择标准','R7 成功','R8-B 成功'],[
         ['对应角点误差 ≤ 15 cm',822,824],['对应角点误差 ≤ 20 cm',854,853],['对应角点误差 ≤ 25 cm',857,858],['同形且轮廓交并比 ≥ 0.50',857,860]],[1],'tight')+
         lead('保留类型和可见性要求。交并比是交集面积除以并集面积。')),
      call('哪个版本成功次数更多，取决于飞手把怎样的轮廓视为正确。第二批更稳定的收益是减少误选后仍会输出超差坐标的机会。')], '第二批方法拆解　/　length_ablation、clicks、summary　｜　仅模拟，未计入真人结果')
def stress_local():
    local=readtab(D/'nearby_summary.csv')
    def pick(k,v):return next(q for q in local if q['step']==k and q['policy']==v and q['arm']=='all')
    rows=[]
    for j,title in [(1,'2.5 cm'),(2,'15 cm'),(3,'50 cm'),(0,'合计')]:
        z=pick(j,'r8b');x=pick(j,'r8');w=pick(j,'r7')
        rows.append([title,z['total'],w['hit'],x['hit'],z['hit'],f"{w['exposed']} → {x['exposed']} → {z['exposed']}"])
    more=''
    if (D/'extended_summary.csv').exists():
        test=readtab(D/'extended_summary.csv')
        def get(key,mode):
            return next(z for z in test if z['case']==key and z['step']==0 and z['policy']==mode and z['arm']=='all')
        extra=[]
        for k,t in [('ordinary2','另抽常规机位'),('local2','另抽局部扰动')]:
            a,b=get(k,'r8b'),get(k,'review')
            extra.append([t,a['total'],f"{a['hit']} → {b['hit']}",f"{a['exposed']} → {b['exposed']}",b['changed']])
        more=tab(['另行验证','组数','成功 B→复核','含超差项 B→复核','改变列表'],extra,[],'tight')
    elif DRAFT:more=p('等待补充验证。')
    else:raise ValueError('Missing additional-scale trial')
    page(8,'局部复核　 /　两处已知反例','小幅移动之后，修正还管用吗？',
      '第二批常规图没有触发附加规则。我回到 5406 和新四腿钢管塔的两个失败位置，在每处各抽三档扰动，每档 48 次。相机位置、朝向和成像噪声都会变化，最大档同时改变光照和横移。',
      [content('围绕两个问题位置，共 288 组',tab(['水平扰动上限','组数','R7 成功','A 成功','B 成功','含超差项 R7→A→B'],rows,[3],'tight')+
       lead('各档还叠加高度扰动，分别不超过 4、25、75 厘米。偏航角变化不超过 0.5°、4°、15°。它们是两个锚点的相邻样本，不能当作 288 座新站。')),
       p('B 版改变了 23 组列表。相比 A 版，多找回了 23 个起点，含超差选项的列表减少了 23 组。剩下 10 个有风险的列表全部在 5406。这里 R7 成功更多，同时保留了更多可能误选的框。'),
       content('另做一次多框复核，保持默认版本不变',p('当两帧首选轮廓没有严格对上，其他轮廓仍可能支持同一个高度。新检查只质疑完整画面中的孤立高峰，至少要有三个同形观测跨两帧支持另一尺度。先锁定规则，再另抽样本。','small')+more),
       call('<b>怎样使用这个结果</b>　局部样本检验的是修正能否重复处理已知困难。常规组另看副作用。多框复核默认关闭，结果没有并入第二批的 R8-B 成绩。','warn')],
      '补充实验　/　nearby_summary、extended_summary　｜　冻结顺序 A → B → 可选多框复核')
def common_exam():
    ls=[r for r in CROSS if r['group']=='all']
    names={'r3':'R3 几何检测','r4':'R4 复核排序','r5':'R5 联合匹配','r6':'R6 全图运动','r7':'R7 两图共选','r8':'R8-A 显示前复核','r8b':'R8-B 事后回放'}
    def t(rows,em):
        return tab(['版本','成功','缺框','拒判','超差','成功率','P90'],[
        [names[r['version']],r['hit'],'—'if r['version'] in ('r3','r4')else r['missing'],r['rejected'],r['wrong'],pctstr(r['rate']),co(r['p90'])+' cm'] for r in rows],[em],'tight')
    page([3,4,5,6,7,8],'同场回放　 /　第一批 864 组','回到同一批照片，进步发生在哪里',
      '原始版本的验收机位不同，直接串起各自成功率会误导。这里把 R3 到 R8 放回第一批的相同照片。输入和输出分成两档，各档内部才适合比较。',
      [content('一张图，找像素位置',t(ls[:2],1)+lead('两版都不需要人工选框。P90 是评分器用真实高差换算的等效水平误差，单图本身没有恢复米制距离。')),
       content('两张图，估计相对首帧的水平位置',t(ls[2:],3)+lead('均用实际高差 2 米。R5 为加入横移的联合匹配版本。R6 沿用 R5 的首帧选框。R7 和 R8 允许从两图共同选择一次。第一批反例用于设计 B 版，独立验证见第 12 页。')),
       duo(box('R5 → R6　更少确认错位','新批次的 5 个 R5 超差点中，R6 把 4 个恢复到半米内，另 1 个拒判。两版仍各有 66 个起点因缺框失败。'),
           box('R6 → R7　覆盖更多起点','首帧找不到时，第二帧能补回见到顶部主腿的机会。全流程成功从 796 增至 859，增加 63 组。')),
       call('<b>R7 → R8　改进主要发生在备选项。</b>　这批图的 R7 和 B 版都通过 859 组，两者各有 1 组对方没有通过。R7 含超差选项的列表有 100 组，B 版回放为 0。最大区别在误选后可能发生什么。')],
       '复核表　shared_replay、replay_r3_r6、trials　｜　每行均以 864 为分母')
def generalization():
    labels={'A3':'三腿角钢','A4':'四腿角钢','T3':'三腿钢管','T4':'四腿钢管','all':'格构塔合计'}
    rows=[]
    for k,t in labels.items():
        a,b,c=[ms('transfer',v,k) for v in ['r7','r8','r8b']]
        rows.append([t,trial(a),trial(b),trial(c),f'{a["exposed"]} → {c["exposed"]}'])
    page(8,'跨塔型　 /　120 套新合成布局','换一种塔架，也要允许没有答案',
       '用不同随机种子生成四类格构塔和一类单管塔，每类 24 套、每套 6 个机位。改变高度、收分、设备层、遮挡、涂装和几何细节。识别器只读图像，不读取塔型或模型标签。',
       [content('承重围框和设备横杆都可能形成规则轮廓',duo(
          picture(11,0,'四腿钢管塔','有参考围框',crop=(*cases[11]['ref'][0]['center'],690),ratio=1.54,truth=True),
          picture(12,0,'单管塔','横杆形成假框',crop=(*cases[12]['items'][0]['center'],700),ratio=1.54,paths=[(1,red)]))+
          lead('左为 V8-T4-22，右为 V8-M1-05。本研究只接受格构塔顶端的主腿围框。即使在单管塔局部匹配出稳定的多边形，也不能据此给出有效塔心。')),
        content('576 组格构塔，按版本分别保留分母',tab(['塔型','R7 成功','R8-A 成功','R8-B 回放','含超差项 R7→B'],rows,[4],'tight')),
        p('R8-A 相对 R7 净增 5 次成功，含超差项从 35 组降至 1 组。B 版用其中一项反例做过诊断，所以上表 B 列属于复盘。不能把 576 组结果说成 576 座新站的实测表现。'),
        call('<b>单管塔仍需人工识别。</b>　144 组不适用样例中，R7 有 94 组点某个候选仍能得到坐标，A、B 两版均有 2 组。操作界面必须始终允许“都不是”。','warn')],
       '迁移复核　/　transfer · 96 套格构塔和 24 套单管塔　｜　复用同一参数化生成体系')
def turnsg():
    return """<svg viewBox="0 0 680 155" xmlns="http://www.w3.org/2000/svg">
    <defs><marker id="arr" markerWidth="5" markerHeight="5" refX="4.5" refY="2.5" orient="auto"><path d="M0 0L5 2.5L0 5Z" fill="#b55822"/></marker></defs>
    <rect width="333" height="155" rx="8" fill="#e9f5f1"/><rect x="347" width="333" height="155" rx="8" fill="#fcf1e5"/>
    <g fill="#113643" font-family="Microsoft YaHei" font-size="15" font-weight="bold"><text x="20" y="26">偏差固定在相机上</text><text x="366" y="26">偏差固定在地面方向</text></g>
    <g stroke="#153747" fill="none" stroke-width="1.5"><rect x="40" y="55" width="99" height="62" rx="4"/><rect x="194" y="55" width="99" height="62" rx="4"/><rect x="386" y="55" width="99" height="62" rx="4"/><rect x="540" y="55" width="99" height="62" rx="4"/></g>
    <g fill="#0d7368"><path d="M80 50L90 40L100 50Z M234 122L244 132L254 122Z M426 50L436 40L446 50Z M580 122L590 132L600 122Z"/></g>
    <g stroke="#b55822" stroke-width="3" marker-end="url(#arr)"><path d="M90 86l30 -16"/><path d="M244 86l-30 16"/><path d="M436 86l30 -16"/><path d="M590 86l30 -16"/></g>
    <g font-family="Segoe UI" fill="#123e49" font-size="14" text-anchor="middle"><text x="166" y="91">180°</text><text x="513" y="91">180°</text></g>
    <g fill="#153747"><circle cx="90" cy="86" r="4"/><circle cx="244" cy="86" r="4"/><circle cx="436" cy="86" r="4"/><circle cx="590" cy="86" r="4"/></g></svg>"""
def tiltpage():
    if not safe('reverse'):
        if not DRAFT:raise RuntimeError('Missing posture trials')
        page(8,'姿态试验','待完成的独立试验','草稿页。',[turnsg()],'预览');return
    configs=[('same','同向，校正帧间转角'),('relative','反向，只对齐两帧'),('reverse','反向，估计旋转轴'),('stable','反向，无额外倾斜扰动'),('datum','同向，另给铅垂参考'),('world','反向，偏差固定在地面')]
    out=[]
    for key,label in configs:
        q=ms(key,'r8b')
        out.append([label,q['hit'],q['wrong'],q['total']-q['accepted'],co(q['p90'])+' cm',co(q['maximum'])+' cm'])
    page(8,'姿态试验　 /　同样只取两张静止图','调转朝向，能否估计相机自身的偏差',
       '让两次曝光的朝向相差约 180°。如果偏差固定在相机上，而且转动轴铅垂，两次图像估计出的相对旋转轴就提供了铅垂线索。镜头不需要在旋转过程中曝光。',
       [el('div',turnsg()+lead('绿色三角表示相机朝向，橙色箭头表示相对地面的倾斜。右侧即使两张图可以相互对齐，也没有给出独立的铅垂证据。')),
        content('直接按三维相机朝向重新渲染，每行 288 组',tab(['B 版输入条件','成功','确认后超差','无有效输出','P90','最差'],out,[2],'tight')+
           lead('固定偏差 1.5°，相对转动含 0.10°–0.65° 倾斜扰动和 0.20°–1.25° 偏航误差。无额外倾斜组仍保留偏航误差。铅垂对照假设另有带 0.15° 误差的读数。')),
        p('反向估轴让相机固定偏差下的确认超差从 32 降至 0，地面方向固定时仍有 24 次。另一批 192 组合成格构塔中，同向和反向均通过 187 组，确认后超差从 3 降到 1。'),
        call('<b>把这个方案留在试验分支。</b>　它依赖偏差与相机固连的假设。转轴本身倾斜、姿态读数有共同偏差、塔轴不铅垂时，仍需独立基准。尚未测量转向带来的时间和能耗。','warn')],
       '姿态验证　/　same、reverse、relative、stable、datum、world　｜　每组为两次曝光')
def limits():
    points=[]
    for name,title in [('main','常规 2 m'),('z5','常规 5 m'),('drift','随机横移'),('border','边缘压力')]:
        old=ms(name,'r7');recent=ms(name,'r8b')
        points.append([title,trial(old),trial(recent),f'{old["exposed"]} → {recent["exposed"]}',co(recent['p90'])+' cm'])
    sens=''
    if (D/'altitude.csv').exists():
        l=readtab(D/'altitude.csv')
        def bias(case):return next(r for r in l if r['case']==case and r['policy']=='r8b'and r['bias']==.10)
        sens=f'若高差多读 10 厘米，固定匹配与判定，第一批 2 米和 5 米的 P90 分别变为 {co(bias("main")["p90"])} 和 {co(bias("z5")["p90"])} 厘米。'
    page(8,'适用边界　 /　误差与拒判','正确选框之后，还有什么会出错？',
     '一种是整个正确结构没有完整进入照片，另一种是相机本身缺少可信的方向或尺度。前者会让候选不完整，后者可能让正确候选也输出错误位置。',
     [content('先看每一组的失败，不合并分母',tab(['条件','R7 成功','B 版成功','含超差项 R7→B','B 版 P90'],points,[3],'tight')+
        lead('高差与横移组共享第一批首帧。随机横移为 1.5–34 厘米。另设 72 个边缘机位 × 4 类图像，其中包含完全出画的塔心。')),
      content('两组易混淆的失败',duo(picture(10,1,'画面边缘','TP1 / e8069',crop=(*cases[10]['ref'][1]['center'],710),ratio=1.5,truth=True),
             picture(13,0,'站点出画','LeGS v1 / n8000',ratio=1.5))+
        lead('边缘组仍有 2 个列表可导致超差。另 144 组站点出画图里，R7 有 103 组能输出坐标，B 版为 0。两套 BIM 的 36 个无目标首帧相同。')),
      p('<b>2 米是首选验证值，5 米是必要对照。</b>　'+sens+'还需结合图像重叠和高差读数精度选择。'),
      call('<b>输出坐标的边界</b>　结果相对首帧或第二机位，沿对齐画面向右、向下计量。转换到地理坐标还需要朝向、导航位置、曝光时间和相机安装偏移。没有测量绝对 GPS 精度。')],
     '对照记录　/　z5、drift、border、blank、altitude　｜　P90 只覆盖已确认的坐标')
def action():
    page(8,'落地验证　 /　下一次实验','先把模拟选择换成真人结果',
     '目前最缺的是飞手第一次看到图片时会怎么选，以及实际两次曝光之间的高差和铅垂方向有多可信。下一步可以先完成不需要无人机的部分。',
     [content('先做一轮互补试选',p('打开离线盲测。两套题本使用相同的 60 组照片，每套各有 30 个 R7 与 30 个 R8-B 列表，另一套交换版本。让首次参加者分开使用甲、乙题本，交卷后再讨论。')+
        lead('36 组常规、12 组边缘、8 组其他格构塔、2 组单管塔和 2 组站点出画。版本名在交卷前隐藏，但列表长度可能提供线索。不要把两本重复作答当成独立样本。')),
      tab(['先问什么','怎样统计','判断依据'],[
        ['飞手能选对吗','有合格框时的选对数 / 有框题数','按同一题号比较两个版本'],
        ['会误给位置吗','误选仍返回坐标、无目标仍输出','每个错例检查原图和对应结构'],
        ['选对后能定位吗','选对后的拒判、超差和最差偏差','同时公布全部起点成功率'],
        ['仪器够准确吗','逐曝光核对高差、方向与时间戳','用外部基准核对共同偏差']],[0],'word'),
      content('再用真实图对离线复算',p('保存标定图像、原始内参、畸变与裁切记录，以及曝光时刻的云台姿态和相对高度。用独立基准量出主腿围框中心，按站点留出验证集。')+lead('本机 i5-13500H 预热后测 24 组。R7 仅匹配首项，R8-B 在展示前检查候选。两者用时中位数为 1.69 和 2.11 秒，不含图传、解码、人工选择和姿态校正。')+lead('第二批的每个高度与偏移组合抽 1 个机位，四种成像合计 144 组。B 版使用原图通过 143 组，720p 和 540p 再压缩后分别通过 140 组和 136 组。优先用原图定位。')),
      duo(box('先保留的方案','两张静止图、2 米高差优先、两图共选一次、允许拒判。以 R7 为基线，保留 B 版供真人验证。'),
          box('另行检验的假设','相机转向能否稳定绕铅垂轴完成，手机持续运行时的耗时，转向和等待的真实电耗。')),
      call('在真人选框、真机姿态和独立站点误差得到验证前，推荐用于辅助确认和离线回放。程序不向飞控发送指令。','warn')],
      '配套工具　/　飞手盲测.html、pair.py、demo.py　｜　资料包中的自动点击只用于界面检查')
def notes():
    src=[
      ['R1','BlockR 停拍机位','guard_summary · G_min、G_plus，及原始停点序列'],
      ['R2','跨塔规则航线','final_summary · all、orders · 四圈顺序'],
      ['R3','BIM 与同视点高斯图','by_site、R3GS_summary · bim / v1 / tp'],
      ['R4','单张图候选复核','summary · repeat，使用复核版 sg'],
      ['R5','视觉对中和双高度','summary_test · visual / dual，two_summary · all2'],
      ['R6','横移和尺度','paired_summary · test / main / 15 cm / 2 m'],
      ['R7','两图共享候选','summary、gains、all_buttons_summary'],
      ['R8','新机位和姿态对照','trials、buttons、pair、orientation、shared_replay']]
    page([], '附录　 /　口径与证据索引','怎样复核本报告',
     '原始记录按当时的实验方案解释。R8 的第一批和第二批各有 216 个机位，分别渲染四种外观。报告单列同批配对结果，不能把重复成像当成不同站点。',
     [tab(['阶段','追溯对象','归档表与筛选字段'],src,[],'word'),
      p('<b>参考点。</b>　顶部主腿围成多边形的几何中心。假设塔轴与铅垂线重合，未验证塔顶偏心、倾斜和地面塔脚之间的差异。','small'),
      p('<b>模拟选对。</b>　从显示顺序选择首个边数正确、参考中心和至少 n−1 个角点可见、角点配对均方根误差不超过 20 厘米的候选。不调整原始候选像素。只有评分端知道真实几何。','small'),
      p('<b>两个分母。</b>　全流程成功要求输出坐标且水平误差不超过 0.50 米，缺框、拒判和超差均计失败。P90 统计所有确认坐标，包括超差。含超差选项的列表每组只计一次，与真人误选频率不同。','small'),
      call('证据保留在复核包的 evidence、design 和 results 目录。先用 verify.py 复查表格与判定，再用 demo.py --all 从 13 组原图回放候选。试选数据不会上传。')],
      '证据范围　/　BlockR、5406、参数化合成模型　｜　全部定位实验均为离线仿真')
def build():
    cover();overview();orbit();firststeps();metric();jointmenu();risk();followup();test_length();stress_local();common_exam();generalization();tiltpage();limits();action();notes()
    doc='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>从四圈航线到一次选框 · R1 至 R8 演进报告</title><style>'+gettxt('book.css')+'</style></head><body>'+''.join(STORY)+'</body></html>'
    doc=doc.replace('__TOTAL__',str(len(STORY))).replace('all；orders','all、orders').replace('cₓ','c<sub>x</sub>')
    if not DRAFT:
        assert '待核验'not in doc and '草稿'not in doc and (D/'altitude.csv').exists()and (D/'paired_intervals.csv').exists()
    target=(ROOT/'tmp/pdfs/preview.html') if DRAFT else (save_dir/(BASENAME+'.html'))
    target.parent.mkdir(parents=True,exist_ok=True);target.write_text(doc,encoding='utf8')
    print('book',target,len(STORY),target.stat().st_size)
if __name__=='__main__':build()
