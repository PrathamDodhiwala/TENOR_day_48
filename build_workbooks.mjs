import fs from "node:fs/promises";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";
const dir=process.argv[2] || process.cwd();
for (const [src,file] of [['workbook_tables','financial_model'],['dictionary_tables','data_dictionary'],['validation_tables','financial_validation']]) {
 const data=JSON.parse(await fs.readFile(dir+'/'+src+'.json','utf8'));
 const wb=Workbook.create({defaultFont:"Helvetica Neue"}); 
 for(const name of Object.keys(data))wb.worksheets.add(name);
 for(const [name,rows] of Object.entries(data)){
  const s=wb.worksheets.getItem(name),cols=rows[0].length;
  s.showGridLines=false;
  s.getCell(1,1).values=[[name]];
  s.getCell(2,1).values=[["TENOR | Synthetic INR · blue = editable"]];
  const title=s.getRangeByIndexes(1,1,1,cols);
  title.format.font={name:"Helvetica Neue",size:14,bold:true,color:"#153A43"};
  title.format.borders={bottom:{style:"thin",color:"#C18B4C"}};
  const range=s.getRangeByIndexes(4,1,rows.length,cols);
  range.values=rows;
  range.format.font={name:"Helvetica Neue",size:10,color:"#153A43"};
  range.format.rowHeight=14;
  range.format.verticalAlignment="center";
  const head=s.getRangeByIndexes(4,1,1,cols);
  head.format.fill="#153A43";head.format.font={name:"Helvetica Neue",size:10,bold:true,color:"#FFFFFF"};head.format.wrapText=true;head.format.rowHeight=30;head.format.horizontalAlignment="center";
  for(let c=0;c<cols;c++){
   const strings=rows.slice(0,100).map(r=>String(r[c]??""));
   const width=Math.max(12,Math.min(58,Math.max(...strings.map(x=>x.length))+2));
   const col=s.getRangeByIndexes(4,1+c,rows.length,1);
   col.format.columnWidth=width;
   if(rows.slice(1).some(r=>typeof r[c]==="number")){s.getRangeByIndexes(5,1+c,rows.length-1,1).setNumberFormat("0.000000");}
  }
  s.getRange("A:A").format.columnWidth=2.83203125;
  if(rows.length>15)s.freezePanes.freezeRows(5);
  const formula=(cell,expression)=>{s.getRange(cell).formulas=[[expression]];s.getRange(cell).format.font.color="#151B20";};
  const input=(cell)=>{s.getRange(cell).format.fill="#FCF1DF";s.getRange(cell).format.font.color="#175CA8";};
  if(name==='Fixed Coupon Pricing'){input('B6:F6');formula('G6','=IF(OR(B6<=0,D6<=-E6,F6<=0),"INVALID",IF(D6=0,B6+B6*C6*F6,B6*C6/E6*(1-(1+D6/E6)^(-E6*F6))/(D6/E6)+B6*(1+D6/E6)^(-E6*F6)))');formula('H6','=G6-B6');}
  if(name==='Zero Coupon Pricing'){input('B6:E8');for(let r=6;r<=8;r++)formula('F'+r,'=IF(OR(B'+r+'<=0,C'+r+'<=-D'+r+',E'+r+'<0),"INVALID",B'+r+'/(1+C'+r+'/D'+r+')^(D'+r+'*E'+r+'))');}
  if(name==='Floating Rate Pricing'){input('B6:F6');formula('G6','=(C6/D6-1)/E6+F6');formula('H6','=B6*G6*E6');}
  if(name==='Accrued Interest'){input('B6:E6');formula('F6','=B6*C6/D6*E6');}
  if(name==='Clean and Dirty Pricing'){input('B6:C6');formula('D6','=B6-C6');}
  if(name==='Yield Curve Bootstrapping'){input('C6:C65');for(let r=6;r<=65;r++)formula('E'+r,r===6?'=1/(1+C6/2)':'=(1-C'+r+'/2*SUM(E$6:E'+(r-1)+'))/(1+C'+r+'/2)');}
  if(name==='Spot Rates'){for(let r=6;r<=65;r++){formula('C'+r,"='Yield Curve Bootstrapping'!E"+r);formula('D'+r,'=-LN(C'+r+')/B'+r);}}
  if(name==='Forward Rates'){for(let r=6;r<=65;r++){const prev=r===6?'1':"'Yield Curve Bootstrapping'!E"+(r-1);const cur="'Yield Curve Bootstrapping'!E"+r;formula('D'+r,'=LN('+prev+'/'+cur+')/(C'+r+'-B'+r+')');formula('E'+r,'=EXP(D'+r+')-1');}}
  if(name==='Par Yield Curve'){for(let r=6;r<=65;r++){formula('C'+r,"='Yield Curve Bootstrapping'!E"+r);formula('D'+r,'=2*(1-C'+r+')/SUM(C$6:C'+r+')');}}
  if(name==='Yield to Worst'){for(let r=6;r<=65;r++)formula('E'+r,'=IF(ISNUMBER(D'+r+'),MIN(C'+r+',D'+r+'),C'+r+')');}
  if(name==='Portfolio Analytics'){input('C6:C65');for(let r=6;r<=65;r++){formula('E'+r,'=C'+r+'*D'+r);formula('I'+r,'=E'+r+'*G'+r+'*0.0001');formula('J'+r,'=E'+r+'/SUM(E$6:E$65)');}}
  if(name==='Executive Summary'){formula('C7',"=SUM('Portfolio Analytics'!E6:E65)");formula('C8',"=SUMPRODUCT('Portfolio Analytics'!J6:J65,'Portfolio Analytics'!F6:F65)");formula('C9',"=SUMPRODUCT('Portfolio Analytics'!J6:J65,'Portfolio Analytics'!G6:G65)");formula('C10',"=SUMPRODUCT('Portfolio Analytics'!J6:J65,'Portfolio Analytics'!H6:H65)");formula('C11',"=SUM('Portfolio Analytics'!I6:I65)");}

 }
 wb.recalculate();
 if(file==='financial_model'){
  console.log('pricing',JSON.stringify(wb.worksheets.getItem('Fixed Coupon Pricing').getRange('G6:H6').values));
  console.log('summary',JSON.stringify(wb.worksheets.getItem('Executive Summary').getRange('C7:C11').values));
 }
 // Export before preview to ensure durable file
 const out=await SpreadsheetFile.exportXlsx(wb);await out.save(dir+'/'+file+'.xlsx');
 console.log('saved',file);
 for(const name of Object.keys(data)){
 try{const image=await wb.render({sheetName:name,range:'A1:'+String.fromCharCode(65+Math.min(data[name][0].length,8))+'9',scale:0.85,format:'png'});await fs.mkdir('/tmp/tenor_wb/render',{recursive:true});await fs.writeFile('/tmp/tenor_wb/render/'+file+'_'+name.replaceAll('/','-')+'.png',new Uint8Array(await image.arrayBuffer()));}catch(e){console.log('render failure',name,e.message);}
 }
}
