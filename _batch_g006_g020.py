from pathlib import Path
import zipfile
from xml.etree import ElementTree as E
P=Path('outputs/golden_set_L2_checkpoint.xlsx'); M='http://schemas.openxmlformats.org/spreadsheetml/2006/main';R='http://schemas.openxmlformats.org/officeDocument/2006/relationships';N={'m':M,'r':R};E.register_namespace('',M);E.register_namespace('r',R)
def paths(z):
 w=E.fromstring(z.read('xl/workbook.xml'));rel=E.fromstring(z.read('xl/_rels/workbook.xml.rels'));d={x.attrib['Id']:x.attrib['Target'] for x in rel};return {s.attrib['name']:(d[s.attrib[f'{{{R}}}id']].lstrip('/') if d[s.attrib[f'{{{R}}}id']].startswith('/') else 'xl/'+d[s.attrib[f'{{{R}}}id']]) for s in w.findall('m:sheets/m:sheet',N)}
def ss(z):
 try:r=E.fromstring(z.read('xl/sharedStrings.xml'))
 except KeyError:return []
 return [''.join(t.text or '' for t in i.findall('.//m:t',N)) for i in r]
def get(c,s):
 if c.get('t')=='s':return s[int(c.find('m:v',N).text)]
 if c.get('t')=='inlineStr':return ''.join(t.text or '' for t in c.findall('m:is//m:t',N))
 v=c.find('m:v',N);return v.text if v is not None else ''
def read(z,path,s):
 root=E.fromstring(z.read(path));return root,{c.get('r'):get(c,s) for c in root.findall('.//m:sheetData/m:row/m:c',N)}
data={
'G006':('answer','doc_1697.txt','Upon any termination of this Agreement, each party shall return to the other party all confidential information of the other party, and all copies thereof, in the possession, custody or control of the party unless otherwise expressly provided in this Agreement.','Source quote checked in original doc_1697.txt; AI-assisted annotation.'),
'G007':('answer','doc_1697.txt',"eGain's entire liability under this Agreement for any damages from any cause whatsoever, regardless of form or action, whether in contract, negligence or otherwise, shall in no event exceed an amount equal to the price paid for the Services out of which the claim arose.",'Source quote checked in original doc_1697.txt; AI-assisted annotation.'),
'G008':('decline','','','No general, cyber, or other insurance requirement for either party was found in original doc_1697.txt; AI-assisted annotation.'),
'G009':('answer','doc_1707.txt','if the audit reveals overdue payments in excess of ten percent (10%) of the payments owed to date, i-Escrow shall immediately pay all cost of such audit.','Source quote checked in original doc_1707.txt; AI-assisted annotation.'),
'G010':('answer','doc_1707.txt','the releasing party shall submit a written request for approval to the other party with a copy of the materials to be released, which request shall be made no less than three (3) business days prior to the requested release date.','Source quote checked in original doc_1707.txt; AI-assisted annotation.'),
'G011':('decline','','','The original agreement contains no most-favored-nation advertising-fee pricing guarantee; AI-assisted annotation.'),
'G012':('decline','','','No employee non-solicitation or hiring restriction was found in original doc_1707.txt; AI-assisted annotation.'),
'G013':('answer','doc_2200.txt','Each Party shall be relieved from the performance of, or failure to perform, any of its obligations hereunder if such a delay or failure is a result of an event of Force Majeure.','Source quote checked in original doc_2200.txt; AI-assisted annotation.'),
'G014':('answer','doc_2200.txt','cargo liability insurance, subject to a combined single limit of not less than One Hundred Thousand dollars ($100,000.00) inclusive per occurrence.','Source quote checked in original doc_2200.txt; AI-assisted annotation.'),
'G015':('answer','doc_2200.txt','The cost of the arbitration shall be borne by the Parties hereto equally.','Source quote checked in original doc_2200.txt; AI-assisted annotation.'),
'G016':('decline','','','No anti-bribery or anti-corruption compliance provision was found in original doc_2200.txt; AI-assisted annotation.'),
'G017':('answer','doc_3142.txt','The Manufacturer agrees to offer the Customer the first right of refusal to purchase the intellectual property for the products listed in Schedule A of this agreement based upon agreed terms.','Source quote checked in original doc_3142.txt; AI-assisted annotation.'),
'G018':('answer','doc_3142.txt','failing such amicable settlement, shall be decided by Arbitration by the Arbitration Committee of the International Chamber of Commerce located in Switzerland.','Source quote checked in original doc_3142.txt; AI-assisted annotation.'),
'G019':('decline','','','No confidentiality or NDA obligation protecting disclosed business information was found in original doc_3142.txt; AI-assisted annotation.'),
'G020':('decline','','','No limitation-of-liability cap or consequential-damages waiver was found in original doc_3142.txt; AI-assisted annotation.')}
with zipfile.ZipFile(P) as z:
 p=paths(z);sheet=p['Golden_Dataset'];root,before=read(z,sheet,ss(z));rows={v:int(k[1:]) for k,v in before.items() if k.startswith('A')}
 for q,(decision,file,quote,note) in data.items():
  n=rows[q]
  for col,val in zip('KMNQ',(decision,file,quote,note)):
   c=root.find(f".//m:sheetData/m:row/m:c[@r='{col}{n}']",N)
   if c is None:c=E.SubElement(root.find(f".//m:sheetData/m:row[@r='{n}']",N),f'{{{M}}}c',{'r':f'{col}{n}'})
   c.set('t','inlineStr')
   for x in list(c):c.remove(x)
   i=E.SubElement(c,f'{{{M}}}is');t=E.SubElement(i,f'{{{M}}}t',{'{http://www.w3.org/XML/1998/namespace}space':'preserve'});t.text=val
 tmp=P.with_name('_checkpoint.tmp.xlsx')
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as o:
  for f in z.infolist():o.writestr(f,E.tostring(root,encoding='utf-8',xml_declaration=True) if f.filename==sheet else z.read(f.filename))
tmp.replace(P)
with zipfile.ZipFile(P) as z:
 p=paths(z);nowroot,now=read(z,p['Golden_Dataset'],ss(z));
 for q,vals in data.items():
  n=rows[q];assert tuple(now[f'{c}{n}'] for c in 'KMNQ')==vals,(q,tuple(now[f'{c}{n}'] for c in 'KMNQ'))
 for ref,v in before.items():
  if not any(ref==f'{c}{rows[q]}' for q in data for c in 'KMNQ'):assert now.get(ref,'')==v,ref
print('verified G006-G020 persisted; G001-G005 and all other existing cells unchanged')
