import json,re
D='/home/claude/runs/2026-12-19_digital-product-passport/logs/screen/'
recs=[json.loads(l) for l in open(D+'batch_4.jsonl')]
P="passing"; N="not about DPP"; F="front matter / conference review / editorial"
EX={}
for i in "S0655 S0659 S0662 S0663 S0668 S0692 S0747 S0749 S0792 S0801 S0805".split(): EX[i]=(F,"Proceedings front matter")
for i in "S0646 S0649 S0650 S0657 S0670 S0674 S0683 S0688 S0690 S0695 S0696 S0698 S0703 S0704 S0705 S0708 S0714 S0730 S0733 S0742 S0743 S0744 S0750 S0751 S0761 S0767 S0775 S0781 S0783 S0784 S0785 S0786 S0793 S0795 S0796 S0797 S0807 S0808 S0811 S0814 S0821 S0823 S0829 S0831 S0835 S0837 S0838 S0839 S0843 S0854 S0855 S0857 S0858".split(): EX[i]=("DPP only mentioned in passing","DPP mentioned briefly; not substantive subject")
for i in "S0678 S0701 S0706 S0771 S0776 S0818 S0841x".split(): EX[i]=("not about DPP","No DPP content in abstract")
EX["S0647"]=("different meaning of DPP/passport","DPP = disaster prevention practices")
EX["S0651"]=("different meaning of DPP/passport","Machinery safety passport, not product passport")
EX["S0822"]=("different meaning of DPP/passport","Machinery safety passport, not DPP")
EX["S0827"]=("different meaning of DPP/passport","Antenna product passport data, unrelated")
EX["S0832"]=("different meaning of DPP/passport","CAD route design; electronic part passport")
EX["S0687"]=("material/building passport only, not DPP","Roof tile recognition for material passports")
H={}  # high
for i in "S0672 S0675 S0679 S0697 S0699 S0712 S0713 S0716 S0717 S0725 S0728 S0729 S0735 S0736 S0739 S0741 S0753 S0756 S0760 S0772 S0777 S0780 S0798 S0803 S0809 S0810 S0816 S0817 S0830 S0859".split(): H[i]=1
tags={}
for i in "S0699 S0712 S0736 S0739 S0741 S0753 S0810 S0817 S0830 S0859 S0644 S0689 S0720x S0681x".split(): tags[i]="Q1;Q2"
for i in "S0684 S0697 S0713 S0716 S0717 S0725 S0760 S0780 S0798 S0813 S0815 S0819 S0841 S0820 S0824 S0794 S0715 S0676 S0654 S0727 S0799 S0700 S0821x S0731x".split(): tags.setdefault(i,"Q2")
notes={"S0644":"Battery passport development strategy via evolutionary game","S0803":"Feasibility of DPP and blockchain in fast fashion","S0772":"Systematic review of DPP implementation and adoption","S0777":"Consumer acceptance of DPP in fashion","S0741":"Drivers and barriers of DPP in electronics","S0725":"ESPR/DPP legal analysis","S0699":"Legal and technical analysis of decentralised DPPs","S0859":"Incentives and benefits for companies implementing DPP"}
out=[]
for r in recs:
    i=r['record_id']
    if i in EX:
        out.append(dict(record_id=i,decision="excluded",exclusion_reason=EX[i][0],note=EX[i][1])); continue
    rel="high" if i in H else "medium"
    out.append(dict(record_id=i,decision="included",relevance=rel,question_tags=tags.get(i,"Q1"),note=notes.get(i,"DPP is a main subject; informs adoption/maturity or trends")))
with open(D+'decisions_4.jsonl','w') as f:
    for o in out: f.write(json.dumps(o,ensure_ascii=False)+"\n")
from collections import Counter
inc=[o for o in out if o['decision']=='included']
print(len(out),len(inc),Counter(o['relevance'] for o in inc),Counter(o['exclusion_reason'] for o in out if o['decision']=='excluded'),Counter(o['question_tags'] for o in inc))
# sanity: included without passport/DPP in title/abstract
for r,o in zip(recs,out):
    if o['decision']=='included' and not re.search(r'passport|DPP',r['title']+(r['abstract'] or '')+str(r.get('keywords')),re.I): print('CHECK',r['record_id'],r['title'])
