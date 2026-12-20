"""Keep cell and complete-pack ratings distinct; do not qualify generic LP labels."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'docs/research/sources/battery-current-screen-2026-10-22'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows=[
 {'mpn':'AKY0300','manufacturer':'Akyga','capacity_mAh':320,'cell_continuous_max_a':.320,
  'pcm_continuous_max_a':None,'pcm_peak_a':None,'pcm_peak_seconds':None,
  'full_pack_continuous_upper_bound_a':.320,'full_pack_limit_documented':False,
  'body_t_w_l_mm':[3.5,31,42.5],'dimension_conditions':'300gf25C; no wires; free-state/lifetime max unqualified',
  'source_pdf':'docs/datasheets/akyga-aky0300.pdf','source_pages':[2,3,5,7,8],
  'retail_ref':'mechanical/five-screw-case-study/battery-candidate.json','retail_exact_package_matched':False,
  'decision':'Not sufficient for full500mA3.3V source capability; PCM separate data missing'},
 {'mpn':'LP293450-PCM-LD/','manufacturer':'EEMB','document_id':'ZJQM-RD-SPC-A02846','document_date':'2017-05-05',
  'capacity_mAh_nom':450,'capacity_mAh_min':400,'cell_continuous_max_a':.900,
  'pcm_continuous_max_a':.500,'pcm_peak_a':1.,'pcm_peak_seconds':3.,
  'full_pack_continuous_upper_bound_a':.500,'full_pack_limit_documented':True,
  'conservative_pack_peak_upper_bound_a':.900,'peak_repeat_duty_cycle_qualified':False,
  'cell_t_w_l_mm':[3.5,34.5,51],'body_t_w_l_mm':[3.5,34.5,52],
  'dimension_conditions':'Complete-pack drawing explicitlyFYI and actual item prevails; no lifetime growth envelope',
  'max_charge_a':.450,'charge_voltage_v':[4.18,4.22],'charge_termination_a':.009,
  'charge_temp_c':[0,45],'pcm_undervoltage_v':[2.9,3.1],'pcm_undervoltage_delay_ms':[115,173],
  'pcm_recovery_v':[3.45,3.55],'pcm_path_resistance_max_ohm':.070,
  'wires':'UL1571 AWG28;30+/-3mm','connector_as_written':'MOLEX51021-02',
  'source_pdf':'docs/datasheets/eemb-lp293450-pcm-2017.pdf','source_pages':[3,7,8],
  'source_url':'https://macrogroup.ru/upload/iblock/abe/cjydtr6r7k8uxbo2zcx8pdzgvmzs4bc1/LP293450.pdf',
  'source_is_confirmed_retail_offer_for_individual':False,'retail_exact_package_matched':False,
  'decision':'500mA continuous pack limit still insufficient; cell900mA is not full-pack rating. Peak does not authorize continuous or repeated pulse operation'},
 {'mpn':'LP323450-PCM-LD/','manufacturer':'EEMB','document_id':'ZJQM-RD-SPC-A03703','document_date':'2018-01-15',
  'capacity_mAh_nom':550,'capacity_mAh_min':500,'cell_continuous_max_a':1.1,
  'pcm_continuous_max_a':.2,'pcm_peak_a':.3,'pcm_peak_seconds':3.,
  'full_pack_continuous_upper_bound_a':.2,'full_pack_limit_documented':True,
  'conservative_pack_peak_upper_bound_a':.3,'peak_repeat_duty_cycle_qualified':False,
  'body_t_w_l_mm':[3.5,34.5,52],'dimension_conditions':'Complete-pack drawing explicitlyFYI; not interchangeable with2019barecell',
  'source_pdf':'docs/datasheets/eemb-lp323450-pcm-2018.pdf','source_pages':[3,7,8],
  'retail_exact_package_matched':False,
  'decision':'Rejected protected configuration for500mA source: PCM200mA continuous/300mA peak dominates1100mA cell'},
 {'mpn':'LP323450','manufacturer':'EEMB','configuration':'bare cell, not protected pack',
  'capacity_mAh_nom':550,'capacity_mAh_min':520,'cell_continuous_max_a':1.1,
  'charge_current_0_to20c_max_a':.165,'existing_charge_factor_scenario_max_below_0p3c':True,'pcm_continuous_max_a':None,
  'pcm_peak_a':None,'pcm_peak_seconds':None,'full_pack_continuous_upper_bound_a':None,
  'full_pack_limit_documented':False,'cell_t_w_l_mm':[3.8,34.5,52],
  'source_pdf':'docs/datasheets/eemb-lp323450-cell-current.pdf','source_pages':[3],
  'source_url':'https://www.eemb.com/product-135','website_t_w_l_mm':[3.8,34.5,52],
  'retail_exact_package_matched':False,
  'decision':'Cell rating is promising, but would need a separate designed protection path and retail identity; current manufacturer size cannot be replaced by older3.5mm pack figure'}]
# Power at the battery's external terminals, downstream R only; identical
# assumptions to prior analytical report, not certified component corner data.
for r in rows:
 i=r['full_pack_continuous_upper_bound_a']
 r['modeled_3p3v_current_a_at3v_eta85_r0p25_iq1ma']=(.85*(3-i*.25)*(i-.001)/3.3 if i else None)
 r['meets_500ma3p3v_in_that_continuous_scenario']=(r['modeled_3p3v_current_a_at3v_eta85_r0p25_iq1ma']>=.5 if i else False)
 r['bom_selected']=False
assert all(not r['meets_500ma3p3v_in_that_continuous_scenario'] for r in rows)
assert rows[1]['conservative_pack_peak_upper_bound_a']==min(rows[1]['cell_continuous_max_a'],rows[1]['pcm_peak_a'])
report={'status':'CELL_VERSUS_PACK_LIMITS_SCREENED_NO_PACK_SELECTED','retrieved_date':'2026-10-22',
 'design_ready':False,'pcb_modified':False,'order_or_vendor_message_sent':False,'candidates':rows,
 'retail_checks':[
 {'url':'https://accu.tomsk.ru/62676-element-litiy-polimernyy--lp323450-550mah.html','retailer':'Vartom',
  'sku':'UT000002619','page_price_rub':550,'shown_quantity':6,'manufacturer':'EEMB',
  'page_capacity_nom_min_mAh':[550,520],'page_t_w_l_mm':[3.5,34.5,51],
  'retail_policy_url':'https://accu.tomsk.ru/sale-rules.html','retail_policy_mentions_card_and_cash':True,
  'exact_protected_suffix_and_datasheet_not_confirmed':True,'rf_delivery_outside_tomsk_qualified':False},
 {'queries':['LP293450 site:chipdip.ru','LP323450 site:chipdip.ru'],
  'result':'No exact qualified card found via web search; do not infer global absence or confirmed stock'},
 {'url':'https://radiomarket.shop/catalog/istochniki-pitaniya/?from_menu=Y',
  'result':'LP293450-PCB-LD470mAh generic/no manufacturer listing; does not matchEEMB450mAh PCM-LD identity'},
 {'url':'https://dtpbattery.en.made-in-china.com/product/EwItWdBSSzhO/China-Ultra-Thin-3mm-Lithium-Polymer-Battery-303450-Lipo-3-7V-500mAh-Battery.html',
  'result':'Supplier page gives contradictory1C and3C discharge, dimensions and configuration not tied to controlled drawing; not a qualified1.5A offer'}],
 'next_design_routes':['Find exact retail protected assembly with independently documented cell andPCM limits near1A continuous and compatible outer dimensions',
  'Or design a separate protection circuit for a documented bare cell after exact retail identity and dimensional requirements are established'],
 'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),
 ROOT/'simulation/battery-aky0300/power-check.json',ROOT/'mechanical/five-screw-case-study/battery-candidate.json',
 *[ROOT/r['source_pdf'] for r in rows]]}}
(OUT/'pack-current-screen.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':report['status'],'limits':[{k:r.get(k) for k in ['mpn','configuration','cell_continuous_max_a','pcm_continuous_max_a','full_pack_continuous_upper_bound_a','modeled_3p3v_current_a_at3v_eta85_r0p25_iq1ma']} for r in rows]},indent=2))
