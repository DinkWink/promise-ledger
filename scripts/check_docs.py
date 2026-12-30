"""Check that every saved report is the company and year its label claims, has readable text, and is not a duplicate.
Prints one line per report; anything after the counts is a warning to look into. Usage: python scripts/check_docs.py"""
import csv,os,re,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.dirname(sys.path[0]))
from textmatch import pdf_pages
nm={'nestle':'nestl','ferrero':'ferrero','pg':'P&G|Procter','sofidel':'sofidel','amazon':'amazon','schwarz':'schwarz','dior':'christian dior','ralphlauren':'ralph lauren','smurfitwestrock':'smurfit|westrock','ball':'ball corporation'}
import collections; hs=collections.Counter()
rows=[r for r in csv.DictReader(open('data/documents.csv',encoding='utf-8')) if r['result']=='ok']
for r in rows: hs[r['sha256']]+=1
for r in rows:
    p=pdf_pages(r['file']); t=' '.join(p); head=re.sub(r'\s+',' ',' '.join(p[:3]))
    y=re.findall(r'\b20[12]\d\b',t); top=collections.Counter(y).most_common(3); blank=sum(len(x.strip())<40 for x in p)
    fl=[]
    if not re.search(nm.get(r['company_id'],re.escape(r['company'].split()[0])),t,re.I): fl.append('NO COMPANY NAME')
    if blank>len(p)*.15: fl.append(f'{blank} pages without text')
    if hs[r['sha256']]>1: fl.append('DUPLICATE FILE')
    if str(r['year_covered'])[:4] not in [k for k,_ in top]: fl.append('year not in top 3')
    if len(re.findall(r'\b(the|and|of)\b',t))<len(p)*5: fl.append('little English')
    print(f"{r['doc_id']:26s}{len(p):4d}p blank {blank:3d} {len(t)//len(p):5d}c/p {top} {' ; '.join(fl)} | {head[:95]}")
