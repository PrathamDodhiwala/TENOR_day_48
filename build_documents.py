from pathlib import Path
import json,pandas as pd,numpy as np
from docx import Document
from docx.shared import Inches,Pt,RGBColor
P=Path(__file__).resolve().parent
def csv(n): return pd.read_csv(P/(n+'.csv'))
def rows(n,cols=None):
 d=csv(n);d=d[cols] if cols else d
 return [d.columns.tolist()]+d.astype(object).where(pd.notna(d),None).values.tolist()
m=json.load(open(P/'metrics.json'))
# Live examples precede snapshot sheets; their values are replaced in JS formulas.
tables={
'Executive Summary':[['Metric','Value','Basis'],['Bond count',60,'Synthetic positions'],['Market value INR',m['market_value_inr'],'Linked portfolio'],['Weighted nominal YTM',m['weighted_nominal_ytm'],'Descriptive'],['Effective duration',m['effective_duration'],'Years'],['Effective convexity',m['effective_convexity'],'Years squared'],['DV01 INR',m['portfolio_dv01_inr'],'INR per bp increase'],['Status','Reference calculations executed','App tests pending']],
'Financial Assumptions':[['Assumption','Value','Classification'],['Settlement','2026-12-17','Synthetic'],['Currency','INR','Source convention'],['Face',100,'Per bond unit'],['Curve interpolation','Log-linear DF','Model specification'],['Risk bump',.0001,'Continuous spot'],['Directional epsilon',.001,'Stress derivative scale'],['Frequency','1, 2, 4','Coupons/year'],['Missing values','Blank','Null'],['Workbook','Live examples; bulk outputs static','Rebuild Python after edits']],
'Bond Master':rows('bond_master'),
'Cash Flow Schedules':rows('bond_cashflows'),
'Fixed Coupon Pricing':[['Face','Coupon rate','Yield','Frequency','Years','Dirty price','Premium/discount'],[100,.06,.07,2,5,0,0]],
'Zero Coupon Pricing':[['Face','Yield','Frequency','Years','Price'],[100,.05,1,5,0],[100,0,1,5,0],[100,-.01,1,5,0]],
'Floating Rate Pricing':[['Face','DF start','DF end','Interval years','Margin','Reset rate','Coupon cashflow'],[100,1,.985,.25,.005,0,0]],
'Accrued Interest':[['Face','Annual coupon','Frequency','Elapsed fraction','Accrued interest'],[100,.06,2,.5,0]],
'Clean and Dirty Pricing':[['Dirty price','Accrued interest','Clean price'],[101.5,1.5,0]],
'Yield to Maturity':rows('expected_yield_results',['bond_id','current_yield','ytm_nominal','effective_annual_yield','interpretation']),
'Yield to Call':rows('expected_yield_results',['bond_id','call_years','ytc_nominal','ytm_nominal']),
'Yield to Worst':rows('expected_yield_results',['bond_id','ytm_nominal','ytc_nominal','ytw_nominal']),
'Discount Factors':rows('expected_discount_factors'),
'Yield Curve Bootstrapping':rows('yield_curve_inputs',['maturity_years','par_yield','dirty_price']) ,
'Spot Rates':rows('expected_discount_factors',['maturity_years','discount_factor','continuous_spot_rate']),
'Forward Rates':rows('expected_forward_rates'),
'Par Yield Curve':rows('expected_discount_factors',['maturity_years','discount_factor','par_yield']),
'Nelson-Siegel Model':rows('curve_fitted_values',['maturity_years','input_spot','ns_fitted']),
'Nelson-Siegel-Svensson Model':rows('curve_fitted_values',['maturity_years','input_spot','nss_fitted']),
'Macaulay Duration':rows('expected_duration_results',['bond_id','macaulay_duration','modified_duration']),
'Modified Duration':rows('expected_duration_results',['bond_id','macaulay_duration','modified_duration']),
'Effective Duration':rows('expected_duration_results',['bond_id','effective_duration','dollar_duration_per_unit','key_rate_sum']),
'Convexity':rows('expected_convexity_results'),
'DV01':rows('expected_dv01_results'),
'Key Rate Duration':rows('expected_key_rate_duration'),
'Credit Spreads':rows('credit_spreads',['bond_id','rating','matched_cashflow_government_ytm','benchmark_ytm_spread_bp','oas_status']),
'Z-Spread':rows('credit_spreads',['bond_id','input_z_spread_decimal','recovered_z_spread_decimal','z_spread_bp']),
'Portfolio Analytics':rows('fixed_income_portfolio',['bond_id','units','dirty_price','market_value','ytm_nominal','effective_duration','effective_convexity','position_dv01','weight']),
'Stress Testing':rows('expected_portfolio_stress'),
'Portfolio Immunisation':rows('portfolio_immunisation'),
'Validation and Reconciliation':[['Reference check','Expected','Status'],['Principal paid per bond',100,'Executed'],['Portfolio weight',1,'Executed'],['Base stress P&L',0,'Executed'],['Bootstrap residual < 1e-12',True,'Executed'],['Yield repricing residual < 1e-8',True,'Executed'],['Validation fixture count',len(csv('validation_cases')),'App actual/pass-fail pending'],['OAS','Not solved','Pending model assumptions']]
}
# Add calculated recurrence column.
for i,r in enumerate(tables['Yield Curve Bootstrapping']): r.append('Calculated DF' if i==0 else 0)
# Data dictionary, field-specific units; reference status per file.
descs={
'ytm_nominal':'Nominal annual yield with bond coupon frequency', 'ytc_nominal':'Nominal yield to single specified call, null if not callable','ytw_nominal':'Minimum nominal YTM/YTC','effective_duration':'Effective duration under government continuous curve shift','yield_convexity':'Analytic fixed-cashflow nominal yield convexity','effective_curve_convexity':'Central government-rate effective convexity','return_pct':'Scenario P&L / base portfolio value (decimal, not 0–100)','inputs_json':'Exact inputs encoded as JSON object','application_actual_result':'Pending application-produced result; blank','application_pass_fail':'Pending application-run comparison; blank','source_classification':'Synthetic data provenance','cashflow_classification':'Contractual schedule or projected floating coupon','weight':'Dirty market-value weight','units':'Number of INR100 face units','key_rate_duration':'Local effective duration at key curve knot','clean_price':'Dirty price less accrued interest, INR per 100 face','dirty_price':'PV of future cashflows including accrued interest, INR per 100 face','accrued_interest':'Coupon accrued at valuation, INR per 100 face','expected_error_condition':'Error code expected for invalid input, otherwise blank','absolute_tolerance':'Absolute error tolerance in output units','expected_result':'Reference numeric result, null for errors'}
def unit(c):
 if c.endswith('_bp'):return 'basis points'
 if c.endswith('_inr') or any(x in c for x in ['position_','market_value','pnl','surplus']):return 'INR'
 if 'date' in c:return 'ISO date'
 if 'duration' in c:return 'years (unless dollar/DV01)'
 if 'convexity' in c:return 'years²'
 if 'years' in c or c.startswith('tau'):return 'years'
 if any(x in c for x in ['rate','yield','spread','weight','fraction','beta','return_pct','margin','discount_factor']):return 'decimal'
 if any(x in c for x in ['price','face','coupon_cashflow','principal','present_value','cashflow','dv01_per']):return 'INR per 100 face (where numeric)'
 return 'dimensionless / text'
dictionary=[['CSV file','Field','Data type','Unit / convention','Nullable','Description']]
for path in sorted(P.glob('*.csv')):
 d=pd.read_csv(path)
 for c in d.columns:
  dictionary.append([path.name,c,'number' if pd.api.types.is_numeric_dtype(d[c]) and not (c.startswith('application_')) else 'text',unit(c),str(bool(d[c].isna().any())),descs.get(c,c.replace('_',' ').capitalize())])
def dump(n,obj):
 (P/(n+'.json')).write_text(json.dumps(obj,allow_nan=False,default=lambda x:x.item() if hasattr(x,'item') else str(x)),encoding='utf8')
dump('workbook_tables',tables);dump('dictionary_tables',{'Field Dictionary':dictionary,'Conventions':[['Convention','Definition'],['Primary key','bond_id; cashflows bond_id + cashflow_no; scenario_id + bond_id'],['Currency','INR'],['Missing data','Blank/null; not zero'],['Unit rates','Decimals except bp fields'],['Data lineage','Synthetic, no external market observations']]})
v=rows('validation_cases')
dump('validation_tables', {'Instructions':[['Field','Explanation'],['Fixtures',str(len(v)-1)+' expected outputs'],['Application result','Blank until independent execution'],['Tolerance','Absolute numeric difference'],['Invalid inputs','Compare error condition'],['Reference verification','See verification.md; no claimed app passes']],'Validation Cases':v})
# BRD document
doc=Document(); sec=doc.sections[0];sec.top_margin=Inches(.6);sec.bottom_margin=Inches(.6);sec.left_margin=Inches(.7);sec.right_margin=Inches(.7)
style=doc.styles['Normal'];style.font.name='Calibri';style.font.size=Pt(10);style.paragraph_format.space_after=Pt(4)
doc.add_heading('TENOR',0);doc.add_paragraph('DAY 48  /  FIXED INCOME & INTEREST RATE INTELLIGENCE','Subtitle')
doc.add_paragraph('Business requirements document | Phase II finance-to-data-science handoff | 17 December 2026')
doc.add_heading('1. Purpose and boundaries',1)
doc.add_paragraph('Deliver a fixed-income educational research workbench with deterministic reference calculations, robust numerical error handling and reproducible portfolio stress analysis. All assets, prices and historical rates are synthetic. No execution, client suitability or live market claims.')
doc.add_heading('2. Functional requirements and acceptance',1)
req=[
('Security directory','Bond master, prices, holdings and cashflow IDs','Search/filter issuer, rating, sector, coupon, maturity; schedule drilldown','Unique IDs, 60 bonds, 1,817 payments; principal 100 per bond'),
('Pricing workspace','Face, frequency 1/2/4, coupon, dates, curve, spread','Coupon timeline, clean/dirty price, accrued interest, yield-price chart','PV reconciles to fixtures within 1e-7 INR/unit; reject invalid dates/rates'),
('Yield laboratory','Dirty quote and future cashflows; single call dates','YTM, current yield, effective annual, YTC/YTW','Root residual <=1e-7, yield error <=1e-9; no solution returned on missing bracket'),
('Curve workbench','Semiannual synthetic par inputs, maturity','Bootstrap, spot, par, forward curves, NS/NSS fit, interpolated curves','60 discount factors positive; bootstrap within 1e-10; no out-of-domain extrapolation'),
('Risk laboratory','Curve, bond cashflows, 1bp bump','Macaulay, modified, effective duration, convexity, DV01 and KRD','Exact units; floating first fixing frozen; six key maturities'),
('Portfolio analytics','Bond IDs, long units, dirty prices','Market value, weighted yield, duration, convexity, DV01, exposure breakdown','Weights sum to 1; position risks aggregate to totals'),
('Scenario analysis','Six key government shocks and corporate z shock in bp','Full repricing and directional duration/convexity P&L with errors','13 scenarios, base P&L 0; each bond reconciles to portfolio'),
('Credit analytics','Base discount factors, target dirty quote','Z-spread, matched-CF benchmark spread, OAS unavailable reason','Z residual <=1e-8; callable OAS not equated to Z'),
('Strategy lab','Equal initial PV zero-coupon legs and liability','Bullet/barbell/ladder/cashflow match scenario surplus','PV and duration matched examples; no trade recommendations'),
('Validation centre','Validation fixtures + independently computed results','Input and error detail, tolerance, pass/fail, downloadable results','743 cases pending app execution; no prefilled passes'),
('Reporting','Current research outputs and assumptions','CSV export, methodology, scenario report','Model version/date, source labels, assumptions and caveats on each export')]
tab=doc.add_table(rows=1,cols=4);tab.style='Light Shading Accent 1'
for j,h in enumerate(['Module','Inputs','Outputs','Acceptance']):tab.rows[0].cells[j].text=h
for r in req:
 for j,c in enumerate(tab.add_row().cells):c.text=r[j]
from docx.oxml import OxmlElement
for idx,row in enumerate(tab.rows):
 trPr=row._tr.get_or_add_trPr()
 trPr.append(OxmlElement('w:cantSplit'))
 if idx==0: trPr.append(OxmlElement('w:tblHeader'))
 for cell in row.cells:
  for par in cell.paragraphs:
   par.paragraph_format.space_after=Pt(2)
   for run in par.runs: run.font.size=Pt(9)
doc.add_heading('3. Calculation sequence and data types',1)
for p in ['Validate finite decimal inputs and headers; use ISO dates, INR, prices per 100 face, decimal rates, bp shocks converted by /10,000, nullable call fields.','Generate coupon and redemption schedules; bootstrap D from par rates; price with curve and credit spread; solve nominal yields from dirty price; compute fixed-cashflow and effective sensitivities; aggregate by dirty market value; reprice shocked curves; reconcile expected vs actual.','Use explicit invalid codes and tolerances as specified in numerical_solver_contract.md. Reserve OAS for a separately calibrated embedded-option model.','Architecture: pure Python calculation functions and independently tested solver layer; FastAPI optional; interactive application may use Plotly or custom charts. Exports must preserve raw numeric values.']:doc.add_paragraph(p)
doc.add_heading('4. Nonfunctional requirements',1)
for p in ['Reproducibility: seed 48, versioned fixtures, deterministic reference assumptions, no rounding before final presentation.','Auditability: display source/assumption, model type, frequency, curve method, price units, and error status. Separate synthetic benchmark inputs from calculated output.','Responsiveness: explore bond data, curves, risk sensitivity, and stress experiments without recalculating unnecessary components; no latency guarantees before testing.','Accessibility: readable axes with units and clear comparison legends; colour is not the only indicator of positive/negative P&L.']:doc.add_paragraph(p)
doc.add_heading('5. Dependencies and acceptance gate',1)
doc.add_paragraph('methodology.md, assumptions.md, technical_handoff.md, numerical_solver_contract.md, data_dictionary.xlsx and validation_cases.csv are normative companion specifications. Reference generation completed; application execution and OAS calibration remain pending. Acceptance requires actual independent implementation outputs across the fixture set and documented handling of any failures.')
doc.save(P/'business_requirements.docx')
