import json

compiled = json.load(open("data/compiled_117_13.json"))
# build boundary tests by hand
blind_tests = [
  # exact limit: report 0700, 1 segment -> 14h = 840 min
  {"report_time":"0700","segments":1,"acclimated":True,"scheduled_fdp_minutes":840,"expected_max_fdp_minutes":840,"expected_allowed":True,"basis":"14 CFR §117.13(a) Table B 0700-1159 1 seg = 14h"},
  {"report_time":"0700","segments":1,"acclimated":True,"scheduled_fdp_minutes":841,"expected_max_fdp_minutes":840,"expected_allowed":False,"basis":"limit+1"},
  {"report_time":"0700","segments":1,"acclimated":True,"scheduled_fdp_minutes":839,"expected_max_fdp_minutes":840,"expected_allowed":True,"basis":"limit-1"},
  # not acclimated: 840-30=810
  {"report_time":"0700","segments":1,"acclimated":False,"scheduled_fdp_minutes":810,"expected_max_fdp_minutes":810,"expected_allowed":True,"basis":"14 CFR §117.13(b)(1)"},
  {"report_time":"0700","segments":1,"acclimated":False,"scheduled_fdp_minutes":811,"expected_max_fdp_minutes":810,"expected_allowed":False,"basis":"not acclimated limit+1"},
  # 7+ segments band 0700 -> 11.5h = 690
  {"report_time":"0700","segments":7,"acclimated":True,"scheduled_fdp_minutes":690,"expected_max_fdp_minutes":690,"expected_allowed":True,"basis":"Table B 7+"},
  {"report_time":"0700","segments":7,"acclimated":True,"scheduled_fdp_minutes":691,"expected_max_fdp_minutes":690,"expected_allowed":False,"basis":"7+ limit+1"},
  # first band 0000-0359, 1 seg = 9h = 540
  {"report_time":"0000","segments":1,"acclimated":True,"scheduled_fdp_minutes":540,"expected_max_fdp_minutes":540,"expected_allowed":True,"basis":"first band exact"},
  {"report_time":"0359","segments":1,"acclimated":True,"scheduled_fdp_minutes":541,"expected_max_fdp_minutes":540,"expected_allowed":False,"basis":"first band +1"},
  # last band 2300-2359, 4 seg = 9h? row 2300: 4=9 -> 540
  {"report_time":"2359","segments":4,"acclimated":True,"scheduled_fdp_minutes":540,"expected_max_fdp_minutes":540,"expected_allowed":True,"basis":"last band exact"},
  {"report_time":"2359","segments":4,"acclimated":True,"scheduled_fdp_minutes":541,"expected_max_fdp_minutes":540,"expected_allowed":False,"basis":"last band +1"},
  # boundary between bands: 0400
  {"report_time":"0400","segments":1,"acclimated":True,"scheduled_fdp_minutes":600,"expected_max_fdp_minutes":600,"expected_allowed":True,"basis":"0400 band 10h"},
  # non-acclimated uses last theater time: report 0700 but last theater 0000 -> 9h=540, minus 30 = 510
  {"report_time":"0700","segments":1,"acclimated":False,"scheduled_fdp_minutes":510,"last_acclimated_time":"0000","expected_max_fdp_minutes":510,"expected_allowed":True,"basis":"14 CFR §117.13(b)(2)"},
  {"report_time":"0700","segments":1,"acclimated":False,"scheduled_fdp_minutes":511,"last_acclimated_time":"0000","expected_max_fdp_minutes":510,"expected_allowed":False,"basis":"theater time +1"},
  # 6 segments band 0500 -> 11h = 660
  {"report_time":"0530","segments":6,"acclimated":True,"scheduled_fdp_minutes":660,"expected_max_fdp_minutes":660,"expected_allowed":True,"basis":"6 seg exact"},
]
# add missing one? need 15 total; we have 15
assert len(blind_tests) == 15, len(blind_tests)

blind = {
  "boundary_tests": blind_tests,
  "reverse_translation": "For unaugmented operations, no certificate holder may assign and no flightcrew member may accept an assignment if the scheduled flight duty period exceeds the limits in Table B (14 CFR 117.13(a)). If not acclimated, reduce the Table B maximum by 30 minutes and base the applicable period on local time at the theater last acclimated (14 CFR 117.13(b))."
}

fixture = {"compile": compiled, "blind": blind}
json.dump(fixture, open("data/fixtures/llm_outputs.json","w"), indent=2)
print("fixture written")
