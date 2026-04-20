# import io
#
# import docx
# from fastapi import FastAPI, File, UploadFile, HTTPException
# from fastapi.responses import JSONResponse
# import fitz
# import json
# import os
# import re
# import numpy as np
# import faiss
# from sentence_transformers import SentenceTransformer
# from typing import List, Dict
# from dotenv import load_dotenv
# from openai import OpenAI
# from docx import Document
# from io import BytesIO
#
# # === Configuration ===
# load_dotenv()
# openai_api_key = os.getenv("OPENAI_API_KEY")
# client = OpenAI(api_key=openai_api_key)
# MODEL_NAME = "gpt-3.5-turbo"
# OUTPUT_DIR = "./output_d1"
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
# app = FastAPI()
# #model = SentenceTransformer("all-MiniLM-L6-v2")
# rules: List[dict] = []
# faiss_index = None
#
# # Define core inter-city stations (excluding Shenfield and Witham)
# INTERCITY_STATIONS = {
#     "Liverpool Street", "Stratford", "Chelmsford", "Colchester", "Manningtree",
#     "Ipswich", "Stowmarket", "Diss", "Norwich"
# }
#
# OUTPUT_FILE = "raw_intercity_matches.json"
#
# def normalize_station(name: str) -> str:
#     # Lowercase and strip unwanted characters
#     return re.sub(r"[^a-zA-Z ]", "", name).lower().strip()
#
# def station_match(name: str) -> str:
#     name_norm = normalize_station(name)
#     for station in INTERCITY_STATIONS:
#         if normalize_station(station) in name_norm or name_norm in normalize_station(station):
#             return station
#     return None
#
#
# def extract_intercity_blocks_from_pdf(pdf_bytes: bytes) -> List[Dict]:
#     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
#     blocks = []
#     current_heading = None
#     current_content = []
#     current_page = 0
#
#     for page_num, page in enumerate(doc):
#         lines = page.get_text().split('\n')
#         for line in lines:
#             line = line.strip()
#             if not line:
#                 continue
#
#             # Match headings like: Partial Line Blockage Between A and B  OR A & B
#             match = re.search(
#                 r"(Partial|Full) Line Blockage Between (.+?) (?:and|&) (.+)", line, re.IGNORECASE)
#             if match:
#                 # Save previous block if exists
#                 if current_heading and current_content:
#                     print(f"Captured: '{current_heading}' on page {current_page + 1}")
#                     blocks.append({
#                         "heading": current_heading,
#                         "content": " ".join(current_content),
#                         "page_index": current_page + 1
#                     })
#
#                 # Parse station names
#                 station_a = match.group(2).strip()
#                 station_b = match.group(3).strip()
#
#                 print(f"Found heading: '{line}' → Stations: '{station_a}' and '{station_b}'")
#
#                 # Validate intercity stations
#                 if station_a in INTERCITY_STATIONS and station_b in INTERCITY_STATIONS:
#                     print("Intercity heading matched")
#                     current_heading = line
#                     current_content = []
#                     current_page = page_num
#                 else:
#                     print("Non-intercity heading — skipping")
#                     current_heading = None
#                     current_content = []
#             elif current_heading:
#                 current_content.append(line)
#
#     # Save final block
#     if current_heading and current_content:
#         print(f"Captured final block: '{current_heading}' on page {current_page + 1}")
#         blocks.append({
#             "heading": current_heading,
#             "content": " ".join(current_content),
#             "page_index": current_page + 1
#         })
#
#     print(f"Total extracted intercity blocks: {len(blocks)}")
#     return blocks
#
# @app.post("/extract-intercity-blocks-pdf")
# def extract_blocks_from_pdf(file: UploadFile = File(...)):
#     pdf_bytes = file.file.read()
#     results = extract_intercity_blocks_from_pdf(pdf_bytes)
#     return results
#
#
#
#
# # === Helper ===
# def contains_intercity_station(text: str) -> bool:
#     for station in INTERCITY_STATIONS:
#         if station.lower() in text.lower():
#             return True
#     return False
#
# def is_potential_rule(line: str) -> bool:
#     return bool(re.search(
#         r"""(
#             per hour:|
#             short[- ]form(ed)?|
#             cancelled|
#             terminate short|
#             reroute(d)?|
#             connect(ion)?|
#             customers should|
#             may be delayed|
#             stop order|
#             amended service|
#             EMU|DMU|
#             school traffic|
#             golden service|
#             stabling|
#             connection held|
#             hold for connection|
#             ticket acceptance|
#             CSL2|
#             stranded|
#             frost|ice|snow|wind|temperature|
#             driver|conductor|catering|
#             unit shortage|
#             rescue
#         )""", line, re.IGNORECASE | re.VERBOSE))
#
# def extract_paragraphs_from_pdf(pdf_bytes) -> List[dict]:
#     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
#     paragraphs = []
#     for i, page in enumerate(doc):
#         text = page.get_text()
#         for line in text.split("\n"):
#             line = line.strip()
#             if len(line) > 40 and is_potential_rule(line):
#                 paragraphs.append({"page": i + 1, "text": line})
#     return paragraphs
#
# def extract_rows_from_docx(docx_bytes) -> List[dict]:
#     doc = Document(BytesIO(docx_bytes))
#     rows = []
#     for table in doc.tables:
#         for row in table.rows[1:]:  # skip header
#             cells = [cell.text.strip() for cell in row.cells]
#             if len(cells) >= 5:
#                 rule_text = (
#                     f"Line: {cells[0]}\n"
#                     f"Service Pattern: {cells[1]}\n"
#                     f"Commercial Objective: {cells[2]}\n"
#                     f"Controller Action: {cells[3]}\n"
#                     f"Comments: {cells[4]}"
#                 )
#                 rows.append({"page": "table", "text": rule_text})
#     return rows
#
# # === Extract text from PDF ===
# def extract_from_pdf(pdf_bytes) -> List[str]:
#     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
#     lines = []
#     for i, page in enumerate(doc):
#         text = page.get_text()
#         for line in text.split("\n"):
#             if any(station in line.upper() for station in INTERCITY_STATIONS):
#                 if len(line.strip()) > 30:
#                     lines.append({"page": i + 1, "text": line.strip()})
#     return lines
#
# # === Extract text from DOCX ===
# def extract_from_docx(docx_bytes) -> List[str]:
#     with open("temp.docx", "wb") as f:
#         f.write(docx_bytes)
#     doc = docx.Document("temp.docx")
#     os.remove("temp.docx")
#     lines = []
#     for para in doc.paragraphs:
#         line = para.text.strip()
#         if any(station in line.upper() for station in INTERCITY_STATIONS):
#             if len(line) > 30:
#                 lines.append({"text": line})
#     return lines
#
# def extract_intercity_paragraphs(pdf_bytes) -> List[dict]:
#     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
#     paragraphs = []
#     for i, page in enumerate(doc):
#         text = page.get_text()
#         for line in text.split("\n"):
#             clean_line = line.strip()
#             if len(clean_line) > 40 and contains_intercity_station(clean_line):
#                 paragraphs.append({"page": i + 1, "text": clean_line})
#     return paragraphs
#
# def call_openai_to_structure_rule(text: str) -> dict:
#     prompt = f"""
# Extract a structured JSON rule from the following railway contingency policy:
#
# \"\"\"{text}\"\"\"
#
# Respond in this JSON format:
# {{
#   "policy_type": "...",
#   "rule_summary": "...",
#   "conditions": {{...}},
#   "action_required": "...",
#   "tags": ["...", "..."]
# }}
# """
#     response = client.chat.completions.create(
#         model=MODEL_NAME,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.2
#     )
#     return json.loads(response.choices[0].message.content)
#
# # def build_faiss_index_from_rules(rules: List[dict]):
# #     summaries = [rule["rule_summary"] for rule in rules]
# #     embeddings = model.encode(summaries)
# #     index = faiss.IndexFlatL2(embeddings[0].shape[0])
# #     index.add(np.array(embeddings))
# #     faiss.write_index(index, f"{OUTPUT_DIR}/faiss_d1_rules.index")
# #     with open(f"{OUTPUT_DIR}/index_to_rule_map.json", "w", encoding="utf-8") as f:
# #         json.dump({i: rule for i, rule in enumerate(rules)}, f, indent=2)
# #     return index
#
# @app.post("/extract")
# def extract_rules(pdf: UploadFile = File(None), docx: UploadFile = File(None)):
#     global rules
#     rules = []
#     failures = []
#     paragraphs = []
#     pdf_rules = []
#     docx_rules = []
#
#     if pdf:
#         pdf_bytes = pdf.file.read()
#         pdf_chunks = extract_paragraphs_from_pdf(pdf_bytes)
#         paragraphs.extend([(chunk, 'pdf') for chunk in pdf_chunks])
#
#     if docx:
#         docx_bytes = docx.file.read()
#         docx_chunks = extract_rows_from_docx(docx_bytes)
#         paragraphs.extend([(chunk, 'docx') for chunk in docx_chunks])
#
#     print(f"Total candidate chunks: {len(paragraphs)}")
#     for para, source in paragraphs:
#         try:
#             rule = call_openai_to_structure_rule(para["text"])
#             if "rule_summary" in rule and rule["rule_summary"]:
#                 rule["source"] = source
#                 rules.append(rule)
#                 if source == 'pdf':
#                     pdf_rules.append(rule)
#                 else:
#                     docx_rules.append(rule)
#                 print(f"Page {para['page']} ({source}) — rule extracted")
#             else:
#                 print(f"Skipped weak rule on page {para['page']} ({source})")
#                 failures.append({"page": para["page"], "source": source, "text": para["text"][:150], "error": "Empty or invalid rule"})
#         except Exception as e:
#             print(f"Failed on page {para['page']} ({source}): {str(e)}")
#             failures.append({"page": para["page"], "source": source, "text": para["text"][:150], "error": str(e)})
#
#     with open(f"{OUTPUT_DIR}/structured_rules.json", "w", encoding="utf-8") as f:
#         json.dump(rules, f, indent=2)
#     with open(f"{OUTPUT_DIR}/pdf_rules.json", "w", encoding="utf-8") as f:
#         json.dump(pdf_rules, f, indent=2)
#     with open(f"{OUTPUT_DIR}/docx_rules.json", "w", encoding="utf-8") as f:
#         json.dump(docx_rules, f, indent=2)
#     with open(f"{OUTPUT_DIR}/failed_chunks.json", "w", encoding="utf-8") as f:
#         json.dump(failures, f, indent=2)
#
#     return {"message": f"Extracted {len(rules)} rules. Failed: {len(failures)}."}
#
# @app.post("/extract/intercity-all")
# async def extract_intercity_rules(pdf: UploadFile = File(...), docx: UploadFile = File(...)):
#     pdf_bytes = await pdf.read()
#     docx_bytes = await docx.read()
#
#     paras_pdf = extract_from_pdf(pdf_bytes)
#     paras_docx = extract_from_docx(docx_bytes)
#     all_paras = paras_pdf + paras_docx
#
#     rules = []
#     seen = set()
#
#     for para in all_paras:
#         rule = call_openai_to_structure_rule(para)
#         if rule:
#             summary_key = rule["rule_summary"].strip().lower()
#             if summary_key not in seen:
#                 seen.add(summary_key)
#                 rule["source"] = "pdf" if para in paras_pdf else "docx"
#                 rules.append(rule)
#
#     with open(f"{OUTPUT_DIR}/intercity_rules.json", "w", encoding="utf-8") as f:
#         json.dump(rules, f, indent=2)
#
#     return JSONResponse({
#         "message": f"Extracted {len(rules)} unique intercity rules.",
#         "output_file": "output_intercity/intercity_rules.json"
#     })
#
#
# # @app.post("/embed")
# # def embed_rules():
# #     global faiss_index
# #     if not rules:
# #         raise HTTPException(status_code=400, detail="No rules extracted yet.")
# #     faiss_index = build_faiss_index_from_rules(rules)
# #     return {"message": "FAISS index built and saved."}
#
# # @app.post("/query")
# # def query_rule(query: str):
# #     global faiss_index
# #     if faiss_index is None:
# #         raise HTTPException(status_code=400, detail="FAISS index not loaded.")
# #     embedding = model.encode([query])
# #     D, I = faiss_index.search(np.array(embedding), k=3)
# #     with open(f"{OUTPUT_DIR}/index_to_rule_map.json", "r", encoding="utf-8") as f:
# #         rule_map = json.load(f)
# #     matches = [rule_map[str(idx)] for idx in I[0]]
# #     return JSONResponse(content=matches)
#
# @app.get("/rules")
# def get_rules():
#     return rules
#
#
#
# # from fastapi import FastAPI, File, UploadFile, HTTPException
# # from fastapi.responses import JSONResponse
# # import fitz
# # import json
# # import os
# # import numpy as np
# # import faiss
# # # from sentence_transformers import SentenceTransformer
# # from typing import List
# # from dotenv import load_dotenv
# # from openai import OpenAI
# # import logging
# #
# # logging.basicConfig(level=logging.INFO)
# # logger = logging.getLogger(__name__)
# #
# # # === Configuration ===
# # load_dotenv()
# # openai_api_key = os.getenv("OPENAI_API_KEY")
# # client = OpenAI(api_key=openai_api_key)
# # MODEL_NAME = "gpt-3.5-turbo"  # Change to "gpt-4" for better extraction
# # OUTPUT_DIR = "./output_d1"
# # os.makedirs(OUTPUT_DIR, exist_ok=True)
# #
# # app = FastAPI()
# # # model = SentenceTransformer("all-MiniLM-L6-v2")
# # rules: List[dict] = []  # in-memory storage of rules
# # faiss_index = None
# #
# # # === Helper Functions ===
# # def extract_paragraphs_from_pdf(pdf_bytes) -> List[str]:
# #     doc = fitz.open(stream=pdf_bytes, filetype="pdf")
# #     paragraphs = []
# #     for i, page in enumerate(doc):
# #         text = page.get_text()
# #         chunks = text.split("\n\n")
# #         for chunk in chunks:
# #             if len(chunk.strip()) > 40:
# #                 paragraphs.append({"page": i + 1, "text": chunk.strip()})
# #     return paragraphs
# #
# # def call_openai_to_structure_rule(text: str) -> dict:
# #     prompt = f"""
# # Extract a structured JSON rule from the following railway contingency policy paragraph:
# #
# # \"\"\"{text}\"\"\"
# #
# # Respond in this JSON format:
# # {{
# #   "policy_type": "...",
# #   "rule_summary": "...",
# #   "conditions": {{...}},
# #   "action_required": "...",
# #   "tags": ["...", "..."]
# # }}
# # """
# #     response = client.chat.completions.create(
# #         model=MODEL_NAME,
# #         messages=[{"role": "user", "content": prompt}],
# #         temperature=0.2
# #     )
# #     return json.loads(response.choices[0].message.content)
# #
# # # def build_faiss_index_from_rules(rules: List[dict]):
# # #     summaries = [rule["rule_summary"] for rule in rules]
# # #     embeddings = model.encode(summaries)
# # #     index = faiss.IndexFlatL2(embeddings[0].shape[0])
# # #     index.add(np.array(embeddings))
# # #     faiss.write_index(index, f"{OUTPUT_DIR}/faiss_d1_rules.index")
# # #     with open(f"{OUTPUT_DIR}/index_to_rule_map.json", "w", encoding="utf-8") as f:
# # #         json.dump({i: rule for i, rule in enumerate(rules)}, f, indent=2)
# # #     return index
# #
# # # === API Endpoints ===
# # @app.post("/extract")
# # def extract_rules(file: UploadFile = File(...)):
# #     global rules
# #     pdf_bytes = file.file.read()
# #     paragraphs = extract_paragraphs_from_pdf(pdf_bytes)
# #     print(f"Total paragraphs extracted: {len(paragraphs)}")
# #     rules = []
# #     failures = []
# #     for para in paragraphs:
# #         try:
# #             rule = call_openai_to_structure_rule(para["text"])
# #             rules.append(rule)
# #             logger.info(f"Page {para['page']} — rule extracted")
# #         except Exception as e:
# #             logger.error(f"Failed on page {para['page']}: {str(e)}")
# #             failures.append({"page": para["page"], "text": para["text"][:150], "error": str(e)})
# #     with open(f"{OUTPUT_DIR}/structured_rules.json", "w", encoding="utf-8") as f:
# #         json.dump(rules, f, indent=2)
# #     with open(f"{OUTPUT_DIR}/failed_chunks.json", "w", encoding="utf-8") as f:
# #         json.dump(failures, f, indent=2)
# #     return {"message": f"Extracted {len(rules)} rules. Failed: {len(failures)}."}
# #
# # # @app.post("/embed")
# # # def embed_rules():
# # #     global faiss_index
# # #     if not rules:
# # #         raise HTTPException(status_code=400, detail="No rules extracted yet.")
# # #     faiss_index = build_faiss_index_from_rules(rules)
# # #     return {"message": "FAISS index built and saved."}
# # #
# # # @app.post("/query")
# # # def query_rule(query: str):
# # #     global faiss_index
# # #     if faiss_index is None:
# # #         raise HTTPException(status_code=400, detail="FAISS index not loaded.")
# # #     embedding = model.encode([query])
# # #     D, I = faiss_index.search(np.array(embedding), k=3)
# # #     with open(f"{OUTPUT_DIR}/index_to_rule_map.json", "r", encoding="utf-8") as f:
# # #         rule_map = json.load(f)
# # #     matches = [rule_map[str(idx)] for idx in I[0]]
# # #     return JSONResponse(content=matches)
# #
# # @app.get("/rules")
# # def get_rules():
# #     return rules


# from fastapi import FastAPI, UploadFile, File
# from typing import List, Tuple
# from fastapi.responses import JSONResponse
# import fitz
# from openai import OpenAI
# from dotenv import load_dotenv
# import os
# import io
#
# from pymongo import MongoClient
#
# import json
#
# load_dotenv()
#
# MONGO_URI = os.getenv("MONGO_URI")
# DB_NAME = os.getenv("DB_NAME")
# COLLECTION_NAME = os.getenv("COLLECTION_NAME")
#
# client = MongoClient(MONGO_URI)
# db = client[DB_NAME]
# collection = db[COLLECTION_NAME]
#
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#
# app = FastAPI()
#
# START_PAGE = 11   # 1-indexed
# END_PAGE = 15
#
# OUTPUT_DIR = "output"
# OUTPUT_FILE = f"{OUTPUT_DIR}/structured_d3_contingencies.json"
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
# page_ranges: List[Tuple[int, int]] = [
#     (9, 13), (41, 44), (45, 48), (62, 64), (86, 90), (106, 108),
#     (109, 112), (113, 115), (116, 118), (119, 121), (122, 124),
#     (125, 127), (128, 130), (131, 133)
# ]
#
# def extract_text_from_pdf(pdf_bytes: bytes, start_page: int, end_page: int) -> str:
#     print("\U0001F4C4 Loading PDF...")
#     text = ""
#     doc = fitz.open("pdf", pdf_bytes)
#     for i in range(start_page - 1, end_page):
#         page_text = doc[i].get_text()
#         print(f"\U0001F4D8 Extracted text from page {i+1}")
#         text += page_text + "\n"
#     doc.close()
#     return text.strip()
#
# def ask_openai_for_json(content: str) -> str:
#     print("\U0001F9E0 Sending content to OpenAI...")
#     example_json = {
#         "contingency_code": "GE01",
#         "title": "Partial Line Blockage Between Liverpool Street and Stratford",
#         "plan_version": 6,
#         "type": "Partial",
#         "affected_section": ["Liverpool Street", "Stratford"],
#         "page_range": [9, 14],
#         "service_schedule": {
#             "running_as_booked": {
#                 "AM_PEAK": {
#                     "Greater Anglia G/E Services": "6 per hour",
#                     "MTR Crossrail Services": "6 per hour"
#                 },
#                 "PM_PEAK": {
#                     "Greater Anglia G/E Services": "6 per hour",
#                     "MTR Crossrail Services": "6 per hour"
#                 },
#                 "OFF_PEAK": {
#                     "Greater Anglia G/E Services": "6 per hour",
#                     "MTR Crossrail Services": "6 per hour"
#                 }
#             },
#             "amended_services": {
#                 "AM_PEAK": {
#                     "Greater Anglia Braintree Shuttle": ["1 per hour", "Braintree - Witham shuttle"],
#                     "Greater Anglia Harwich Shuttle": ["1 per hour", "Manningtree - Harwich shuttle"],
#                     "Greater Anglia Southminster Shuttle": ["1 per hour", "Southminster - Wickford shuttle"],
#                     "MTR Crossrail Services": ["2 per hour",
#                                                "Gidea Park - Stratford Shuttle, then ECS to Gidea Park for next working"]
#                 },
#                 "PM_PEAK": {
#                     "Greater Anglia Braintree Shuttle": ["1 per hour", "Braintree - Witham shuttle"],
#                     "Greater Anglia Harwich Shuttle": ["1 per hour", "Manningtree - Harwich shuttle"],
#                     "Greater Anglia Southminster Shuttle": ["1 per hour", "Southminster - Wickford shuttle"],
#                     "MTR Crossrail Services": ["2 per hour",
#                                                "ECS Gidea Park - Stratford to form Stratford - Gidea Park Shuttle"]
#                 },
#                 "OFF_PEAK": {
#                     "Greater Anglia Braintree Shuttle": ["1 per hour", "Braintree - Witham shuttle"],
#                     "Greater Anglia Harwich Shuttle": ["1 per hour", "Manningtree - Harwich shuttle"],
#                     "Greater Anglia Southminster Shuttle": ["1 per hour", "Southminster - Wickford shuttle"]
#                 }
#             },
#             "cancelled": {
#                 "AM_PEAK": [
#                     "All Greater Anglia services affected by this problem will be subject to cancellation and short notice alterations",
#                     "All MTR Crossrail services affected by this problem will be subject to cancellation and short notice alterations"
#                 ],
#                 "PM_PEAK": [
#                     "All Greater Anglia services affected by this problem will be subject to cancellation and short notice alterations",
#                     "All MTR Crossrail services affected by this problem will be subject to cancellation and short notice alterations"
#                 ],
#                 "OFF_PEAK": [
#                     "All Greater Anglia services affected by this problem will be subject to cancellation and short notice alterations",
#                     "All MTR Crossrail services affected by this problem will be subject to cancellation and short notice alterations"
#                 ]
#             }
#         },
#         "instructions_to_signallers_controllers": [
#             "Priority should always be given to the TOC on the unaffected lines (GA for electric lines, MTR for main lines).",
#             "Avoid crossing up/down services over same junctions. Example: use Wheler Street and Bethnal Green West Jn.",
#             "Sub lines not to be used for GE services."
#         ],
#         "operational_resources_required": [
#             "MOMs or maintenance staff at each end of the affected section to assist with train movements across lines."
#         ],
#         "critical_infrastructure": {
#             "points": "All points between Liverpool Street and Bethnal Green may impact plan implementation."
#         },
#         "customer_service_staff_deployment": {
#             "tfl_rail": [
#                 "CSL2 and line status declared by TFL Control",
#                 "TFL Rail staff follow local PIDD plan",
#                 "CAT Team to assist staff/customers as required"
#             ],
#             "greater_anglia": [
#                 "CSL2 mobilised East and West via on-call structure",
#                 "HQ support to Liverpool Street",
#                 "RPIs and MTST at Liverpool Street, Stratford, Shenfield",
#                 "Driver Manager support at Liverpool Street, Stratford, Shenfield via On-Call Operations East",
#                 "Contingency info on TIM monitors at depots: Liverpool Street, Colchester, Clacton, Ilford, Southend, Ipswich, Norwich",
#                 "Last shuttle at Wickford to be held for Southend connection"
#             ]
#         },
#         "alternative_transport": [
#             "London Buses (any reasonable route)",
#             "London Underground (any reasonable route)",
#             "Abellio Greater Anglia between Liverpool Street and Shenfield",
#             "TfL Rail between Liverpool Street and Shenfield",
#             "c2c between Fenchurch Street and Southend Central via Upminster",
#             "London Overground (any reasonable route)",
#             "London Overground between Romford and Upminster",
#             "Great Northern services from King’s Cross to Cambridge/Ely for connections to Norwich"
#         ],
#         "customer_message": {
#             "tfl_rail": {
#                 "description": "Minor/severe delays. Amended service between Stratford and Gidea Park.",
#                 "valid_tickets": [
#                     "London Buses",
#                     "London Underground",
#                     "DLR",
#                     "London Overground",
#                     "Abellio Greater Anglia",
#                     "c2c services"
#                 ]
#             },
#             "greater_anglia": {
#                 "status": "Delays or cancellations due to [delay reason].",
#                 "affected_services": [
#                     "Liverpool Street ↔ Braintree",
#                     "Chelmsford",
#                     "Witham",
#                     "Colchester",
#                     "Colchester Town",
#                     "Harwich",
#                     "Southminster"
#                 ],
#                 "ticket_acceptance": [
#                     "London Buses and Underground on reasonable routes",
#                     "TfL Rail",
#                     "c2c"
#                 ],
#                 "special_notice": "Customers can use London Underground Central line with GA tickets"
#             }
#         },
#         "electronic_information": {
#             "greater_anglia": {
#                 "timestamp": "xx:xx",
#                 "status_summary": "1 of the 2 lines London-bound/Stratford-bound is closed. Assessment and reopening in progress.",
#                 "service_note": "Reduced train service to/from London Liverpool Street",
#                 "route_summaries": {
#                     "London – Southend/Southminster": "20-minute frequency. Shuttle at Wickford.",
#                     "London – Chelmsford, Colchester, Clacton, Ipswich, Norwich": "Reduced service. Change at Colchester for Harwich.",
#                     "All other GA routes": "Good service."
#                 }
#             },
#             "mtr_crossrail": {
#                 "timestamp": "xx:xx",
#                 "service_summary": "Ten-minute frequency London–Shenfield stopping services. GA tickets accepted on Underground and buses."
#             }
#         },
#         "internal_message": {
#             "note": "GE01 in operation. With/without amendments.",
#             "freight": "Eastbound freight held at Westbourne Rd Jn until path identified. Liaise with SSM Upminster."
#         },
#         "estimated_journey_delay": "Up to [xx] minutes",
#         "version_date": "May 2017",
#         "issue": 6
#     }
#
#     prompt = f"""
#     You are an expert at converting railway disruption contingency plans into structured JSON.
#
#     Here is an example of the correct structure you should follow:
#     {json.dumps(example_json, indent=2)}
#
#     Now convert the following content into the same structure. Return only valid JSON, no extra text.
#
#     CONTENT:
#     {content}
#     """
#     response = client.chat.completions.create(
#         model="gpt-4",
#         messages=[
#             {"role": "system", "content": "You are a contingency plan structuring assistant."},
#             {"role": "user", "content": prompt}
#         ],
#         temperature=0.2
#     )
#     print("Response received from OpenAI.")
#     return response.choices[0].message.content
#
# @app.post("/extract-contingencies")
# async def extract_all_contingencies(file: UploadFile = File(...)):
#     print(f"Received file: {file.filename}")
#     contents = await file.read()
#
#     all_results = []
#     for (start, end) in page_ranges:
#         print(f"Processing pages {start} to {end}...")
#         text = extract_text_from_pdf(contents, start, end)
#         try:
#             response = ask_openai_for_json(text)
#             cleaned = response.strip().strip("`").strip("json").strip()
#             data = json.loads(cleaned)
#             all_results.append(data)
#         except Exception as e:
#             print(f"Failed to process pages {start}-{end}: {str(e)}")
#
#     with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
#         json.dump(all_results, f, indent=2)
#
#     print(f"Saved full JSON to {OUTPUT_FILE}")
#     return JSONResponse(content={"status": "success", "count": len(all_results), "output_file": OUTPUT_FILE})

# @app.post("/upload-schedules")
# async def upload_json_file(file: UploadFile = File(...)):
#     content = await file.read()
#     try:
#         json_lines = content.decode("utf-8").splitlines()
#
#         inserted_count = 0
#         for line in json_lines:
#             line = line.strip()
#             if not line:
#                 continue
#             try:
#                 obj = json.loads(line)
#                 if "JsonScheduleV1" in obj:
#                     collection.insert_one(obj["JsonScheduleV1"])
#                     inserted_count += 1
#             except json.JSONDecodeError:
#                 continue
#
#         return JSONResponse(
#             content={"status": "success", "inserted": inserted_count}, status_code=200
#         )
#
#     except Exception as e:
#         return JSONResponse(content={"status": "error", "message": str(e)}, status_code=500)
#

# from fastapi import FastAPI, UploadFile, File
# from fastapi.responses import JSONResponse
# import fitz  # PyMuPDF
# from openai import OpenAI
# import os
# import json
# from dotenv import load_dotenv
#
# # Load env variables
# load_dotenv()
# OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
#
# # Init
# client = OpenAI(api_key=OPENAI_API_KEY)
# app = FastAPI()
#
# # Constants
# OUTPUT_DIR = "output"
# os.makedirs(OUTPUT_DIR, exist_ok=True)
#
# START_PAGE = 1
# END_PAGE = 20  # Adjust as needed
# CHUNK_SIZE = 2
# OUTPUT_FILE = f"{OUTPUT_DIR}/D2_tables_1_20.json"
#
# # PDF text extractor
# def extract_text_from_pdf(pdf_bytes: bytes, start_page: int, end_page: int) -> str:
#     doc = fitz.open("pdf", pdf_bytes)
#     text = ""
#     for i in range(start_page - 1, min(end_page, len(doc))):  # 0-indexed
#         text += doc[i].get_text() + "\n"
#     doc.close()
#     return text.strip()
#
# # GPT call
# def ask_gpt_to_extract_tables(chunk_text: str) -> dict:
#     prompt = f"""
# You are an expert at extracting structured tables from railway PDF documents.
#
# From the following text, extract all tables and relevant section titles into the following JSON format:
# {{
#   "section_title": "...",
#   "tables": [
#     {{
#       "table_title": "...",
#       "rows": [
#         [... column values as string ...]
#       ]
#     }}
#   ]
# }}
#
# Return only JSON without explanation.
#
# Text:
# \"\"\"
# {chunk_text}
# \"\"\"
# """
#     response = client.chat.completions.create(
#         model="gpt-4",
#         messages=[
#             {"role": "system", "content": "You extract tables from transport PDFs into structured JSON."},
#             {"role": "user", "content": prompt}
#         ],
#         temperature=0.2
#     )
#     return response.choices[0].message.content
#
# # API route
# @app.post("/extract-tables-d2")
# async def extract_tables_from_d2(file: UploadFile = File(...)):
#     try:
#         pdf_bytes = await file.read()
#         combined_results = []
#
#         # Chunk loop
#         for i in range(START_PAGE, END_PAGE + 1, CHUNK_SIZE):
#             print(f"Processing pages {i} to {i + CHUNK_SIZE - 1}")
#             chunk_text = extract_text_from_pdf(pdf_bytes, i, i + CHUNK_SIZE - 1)
#             gpt_response = ask_gpt_to_extract_tables(chunk_text)
#
#             try:
#                 chunk_data = json.loads(gpt_response)
#                 combined_results.append(chunk_data)
#             except json.JSONDecodeError:
#                 print(f"Invalid JSON on pages {i}-{i + CHUNK_SIZE - 1}")
#                 continue
#
#         # Save to file
#         with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
#             json.dump(combined_results, f, indent=2)
#
#         return JSONResponse(content={"status": "success", "chunks_extracted": len(combined_results)})
#
#     except Exception as e:
#         return JSONResponse(content={"status": "error", "message": str(e)}, status_code=500)


# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import List
# import json
# from datetime import datetime, timedelta
#
# app = FastAPI()
#
# ----- Input Models -----
# class ContingencyRequest(BaseModel):
#     location: List[str]  # Two station names
#     type: str
#     time: str  # Format: HH:MM
#     expected_delay_minutes: int
#
# # ----- Helper Functions -----
# def parse_schedule_time(t: str) -> datetime:
#     if not t:
#         return None
#     has_half = t.endswith("H")
#     t = t.rstrip("H")
#     try:
#         dt = datetime.strptime(t, "%H%M")
#         if has_half:
#             dt += timedelta(seconds=30)
#         return dt
#     except ValueError:
#         return None
#
# # ----- Load Data -----
# with open("output/structured_d3_contingencies.json") as f:
#     contingency_data = json.load(f)
#
# with open("json/livst-nrch-list.json") as f:
#     livst_nrch_data = json.load(f)
#
# with open("json/filtered_stations.json") as f:
#     station_info = json.load(f)
#
# # ----- Utility -----
# def classify_time_period(time_str: str):
#     t = datetime.strptime(time_str, "%H:%M").time()
#     if t >= datetime.strptime("06:00", "%H:%M").time() and t <= datetime.strptime("09:59", "%H:%M").time():
#         return "AM_PEAK"
#     elif t >= datetime.strptime("16:00", "%H:%M").time() and t <= datetime.strptime("19:00", "%H:%M").time():
#         return "PM_PEAK"
#     else:
#         return "OFF_PEAK"

# ----- Main Endpoint -----
# @app.post("/get-contingency-plan")
# def get_contingency_plan(request: ContingencyRequest):
#     if len(request.location) != 2:
#         raise HTTPException(status_code=400, detail="Location must include two stations")
#
#     station_a, station_b = map(str.upper, request.location)
#     match_type = request.type.lower()
#     peak_period = classify_time_period(request.time)
#
#     print(f"\U0001F50D Looking for contingency matching: {station_a} ↔ {station_b}, Type: {match_type}, Period: {peak_period}")
#
#     # Find acronym for station_a
#     acronym = None
#     for entry in station_info:
#         if entry["name"] == station_a:
#             acronym = entry["acronym"]
#             break
#
#     if not acronym:
#         raise HTTPException(status_code=404, detail=f"Station acronym not found for {station_a}")
#
#     # Match contingency plan
#     matched_plan = None
#     for plan in contingency_data:
#         affected = [s.lower() for s in plan.get("affected_section", [])]
#         if all(station.lower() in affected for station in [station_a, station_b]) and plan.get("type", "").lower() == match_type:
#             matched_plan = plan
#             break
#
#     if not matched_plan:
#         return {"status": "not_found", "message": "No matching contingency found for given location and type."}
#
#     # Parse request time
#     request_time = datetime.strptime(request.time, "%H:%M")
#     cutoff_time = datetime.strptime("01:33", "%H:%M")
#     if cutoff_time <= request_time:
#         cutoff_time += timedelta(days=1)
#
#     # Find matching trains
#     matching_trains = []
#     for train in livst_nrch_data:
#         locations = train.get("JsonScheduleV1", {}).get("schedule_segment", {}).get("schedule_location", [])
#         for loc in locations:
#             if loc.get("tiploc_code") == acronym:
#                 arr_time_raw = loc.get("arrival") or loc.get("pass") or loc.get("departure")
#                 arr_time = parse_schedule_time(arr_time_raw)
#                 if not arr_time:
#                     continue
#                 if arr_time < request_time:
#                     arr_time += timedelta(days=1)
#                 if request_time <= arr_time <= cutoff_time:
#                     matching_trains.append({
#                         "train_uid": train["JsonScheduleV1"]["CIF_train_uid"],
#                         "signalling_id": train["JsonScheduleV1"]["schedule_segment"].get("signalling_id"),
#                         "arrival_time": arr_time.strftime("%H:%M:%S"),
#                         "at": acronym
#                     })
#
#     print(f"\u2705 Found {len(matching_trains)} trains passing through {acronym} from {request.time} to 01:33")
#
#
#     return {
#         "status": "success",
#         "contingency_code": matched_plan.get("contingency_code"),
#         "trains_passing_through": matching_trains
#     }

# @app.post("/get-contingency-plan")
# def get_contingency_plan(request: ContingencyRequest):
#     if len(request.location) != 2:
#         raise HTTPException(status_code=400, detail="Location must include two stations")
#
#     station_a, station_b = map(str.upper, request.location)
#     match_type = request.type.lower()
#     peak_period = classify_time_period(request.time)
#
#     print(f"Looking for contingency matching: {station_a} ↔ {station_b}, Type: {match_type}, Period: {peak_period}")
#
#     # Find acronym for station_a
#     acronym = next((s["acronym"] for s in station_info if s["name"] == station_a), None)
#     if not acronym:
#         raise HTTPException(status_code=404, detail=f"Station acronym not found for {station_a}")
#
#     # Match contingency plan
#     matched_plan = next(
#         (p for p in contingency_data
#          if all(station.lower() in [s.lower() for s in p.get("affected_section", [])]
#                 for station in [station_a, station_b]) and p.get("type", "").lower() == match_type),
#         None
#     )
#     if not matched_plan:
#         return {"status": "not_found", "message": "No matching contingency found for given location and type."}
#
#     request_time = datetime.strptime(request.time, "%H:%M")
#     cutoff_time = datetime.strptime("01:33", "%H:%M")
#     if cutoff_time <= request_time:
#         cutoff_time += timedelta(days=1)
#
#     # Classify trains by peak period
#     trains_by_peak = {
#         "AM_PEAK": [],
#         "PM_PEAK": [],
#         "OFF_PEAK": []
#     }
#
#     for train in livst_nrch_data:
#         train_uid = train["JsonScheduleV1"]["CIF_train_uid"]
#         signalling_id = train["JsonScheduleV1"]["schedule_segment"].get("signalling_id")
#         locations = train["JsonScheduleV1"]["schedule_segment"].get("schedule_location", [])
#
#         for loc in locations:
#             if loc.get("tiploc_code") == acronym:
#                 arr_time_raw = loc.get("arrival") or loc.get("pass") or loc.get("departure")
#                 arr_time = parse_schedule_time(arr_time_raw)
#                 if not arr_time:
#                     continue
#                 if arr_time < request_time:
#                     arr_time += timedelta(days=1)
#                 if request_time <= arr_time <= cutoff_time:
#                     classified_peak = classify_time_period(arr_time.strftime("%H:%M"))
#                     trains_by_peak[classified_peak].append({
#                         "train_uid": train_uid,
#                         "signalling_id": signalling_id,
#                         "arrival_time": arr_time.strftime("%H:%M"),
#                         "at": acronym
#                     })
#                     break  # Move to next train
#
#     # Update contingency service schedule with delays
#     updated_schedule = matched_plan.get("service_schedule", {}).get("running_as_booked", {})
#     for period in ["AM_PEAK", "PM_PEAK", "OFF_PEAK"]:
#         if period in updated_schedule:
#             updated_schedule[period]["Greater Anglia G/E Services"] = {
#                 "note": "All below trains will be delayed by 6 hours.",
#                 "train_uids": [t["train_uid"] for t in trains_by_peak[period]]
#             }
#
#     return {
#         "status": "success",
#         "contingency_code": matched_plan.get("contingency_code"),
#         "title": matched_plan.get("title"),
#         "affected_section": matched_plan.get("affected_section"),
#         "expected_delay": f"Up to {request.expected_delay_minutes} minutes",
#         "running_as_booked": updated_schedule,
#         "amended_services": matched_plan.get("amended_services"),
#         "alternative_transport": matched_plan.get("alternative_transport", []),
#         "customer_message": matched_plan.get("customer_message", {}),
#     }



## livst-nrwh.json to livst-nrwh-list.json
# def convert_jsonl_to_array(input_path: str, output_path: str):
#     records = []
#     with open(input_path, "r", encoding="utf-8") as infile:
#         for line in infile:
#             if line.strip():
#                 try:
#                     records.append(json.loads(line.strip()))
#                 except json.JSONDecodeError as e:
#                     print(f"Skipping invalid line: {e}")
#
#     with open(output_path, "w", encoding="utf-8") as outfile:
#         json.dump(records, outfile, indent=2)
#     print(f"Converted {len(records)} records to {output_path}")
#

# convert_jsonl_to_array("livst-nrch.json", "json/livst-nrch-list.json")


# #Input CSV and output JSON file names
# csv_file = 'stations.csv'
# json_file = 'json/stations.json'
#
# # Read CSV and convert to list of dictionaries
# stations = []
# with open(csv_file, newline='', encoding='utf-8') as csvfile:
#     reader = csv.DictReader(csvfile)
#     for row in reader:
#         stations.append(row)
#
# # Write to JSON
# with open(json_file, 'w', encoding='utf-8') as jsonfile:
#     json.dump(stations, jsonfile, indent=2)
#
# print(f"Converted {csv_file} to {json_file}")


## List of required TIPLOC codes
# required_tiplocs = [
#     'LIVST', 'BTHNLGR', 'BOWJ', 'STFD', 'MRYLAND', 'FRSTGTJ', 'ILFORD', 'GIDEAPK',
#     'SHENFLD', 'CHLMSFD', 'WITHAME', 'MRKSTEY', 'CLCHSTR', 'MANNGTR', 'IPSWHJN',
#     'IPSWICH', 'IPSWESJ', 'IPSWEPJ', 'STWMRKT', 'HAGHLYJ', 'DISS', 'TROWSEJ',
#     'TRWSSBJ', 'NRCHTPJ', 'NRCH'
# ]
#
# # Paths
# input_file = "json/stations.json"
# output_file = "json/filtered_stations.json"
#
# # Load source data
# with open(input_file, "r", encoding="utf-8") as f:
#     data = json.load(f)
#
# # Filter based on TIPLOC codes
# filtered_data = [
#     entry for entry in data
#     if entry.get("acronym") in required_tiplocs
# ]
#
# # Save filtered data
# with open(output_file, "w", encoding="utf-8") as f:
#     json.dump(filtered_data, f, indent=2)
#
# print(f"Filtered {len(filtered_data)} entries saved to {output_file}")



#

# import json
# from datetime import datetime, timedelta
#
# # Load the JSON file
# with open("json/livst-nrch-list.json", "r", encoding="utf-8") as f:
#     data = json.load(f)
#
# latest_time = None
# latest_train = None
#
# for entry in data:
#     schedule = entry.get("JsonScheduleV1", {})
#     locations = schedule.get("schedule_segment", {}).get("schedule_location", [])
#
#     for loc in locations:
#         if loc.get("tiploc_code") == "NRCH":
#             arrival = loc.get("arrival")
#             if arrival:
#                 time_str = arrival.replace("H", "")
#                 try:
#                     base_time = datetime.strptime(time_str, "%H%M")
#
#                     # Adjust early morning times as next day (01:00–04:59)
#                     if base_time.hour < 5:
#                         base_time += timedelta(days=1)
#
#                     if not latest_time or base_time > latest_time:
#                         latest_time = base_time
#                         latest_train = schedule.get("CIF_train_uid")
#                 except ValueError:
#                     print(f"Skipping invalid time format: {arrival}")
#
# # Output result
# if latest_time:
#     time_display = latest_time.strftime("%H:%M")
#     print(f"Latest arrival at NRCH: {time_display} by train {latest_train}")
# else:
#     print("No valid arrival time found for NRCH.")

# from fastapi import FastAPI
# import json
# from uuid import uuid4
# import faiss
# import numpy as np
# from openai import OpenAI
# from dotenv import load_dotenv
# import os
#
# app = FastAPI()
# # Load API key
# load_dotenv()
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#
# # -------- Chunking Functions --------
# def chunk_d2_tables(data):
#     chunks = []
#     for entry in data:
#         section = entry.get("section_title", "")
#         for table in entry.get("tables", []):
#             table_title = table.get("table_title", "")
#             for row in table.get("rows", []):
#                 row_text = " | ".join(row)
#                 full_text = f"Section: {section} | Table: {table_title} | Row: {row_text}"
#                 chunks.append({
#                     "id": str(uuid4()),
#                     "text": full_text,
#                     "source": "D2"
#                 })
#     return chunks
#
# def chunk_d3_contingencies(data):
#     chunks = []
#     for entry in data:
#         parts = [f"{k.upper()}: {v}" if not isinstance(v, (dict, list)) else "" for k, v in entry.items()]
#         for k, v in entry.items():
#             if isinstance(v, dict):
#                 for sk, sv in v.items():
#                     if isinstance(sv, dict):
#                         parts.append(f"{k} > {sk}: {json.dumps(sv)}")
#                     elif isinstance(sv, list):
#                         parts.append(f"{k} > {sk}: {'; '.join(map(str, sv))}")
#                     else:
#                         parts.append(f"{k} > {sk}: {sv}")
#             elif isinstance(v, list):
#                 parts.append(f"{k}: {'; '.join(map(str, v))}")
#         full_text = f"Contingency: {entry.get('title', '')} | Code: {entry.get('contingency_code', '')}\n" + "\n".join(parts)
#         chunks.append({
#             "id": str(uuid4()),
#             "text": full_text,
#             "source": "D3"
#         })
#     return chunks
#
# # -------- Load JSON Data --------
# with open("output/D2_tables_1_20.json", "r", encoding="utf-8") as f:
#     d2_data = json.load(f)
# with open("output/structured_d3_contingencies.json", "r", encoding="utf-8") as f:
#     d3_data = json.load(f)
#
# d2_chunks = chunk_d2_tables(d2_data)
# d3_chunks = chunk_d3_contingencies(d3_data)
#
# # -------- Embedding --------
# def get_openai_embeddings(texts, model="text-embedding-3-small"):
#     embeddings = []
#     batch_size = 100
#     for i in range(0, len(texts), batch_size):
#         batch = texts[i:i + batch_size]
#         response = client.embeddings.create(model=model, input=batch)
#         embeddings.extend([np.array(e.embedding, dtype=np.float32) for e in response.data])
#     return embeddings
#
# # D2
# d2_texts = [chunk["text"] for chunk in d2_chunks]
# d2_embeddings = get_openai_embeddings(d2_texts)
# np.save("json/faiss_d2_embeddings.npy", np.array(d2_embeddings))
# with open("json/faiss_d2_metadata.json", "w", encoding="utf-8") as f:
#     json.dump(d2_chunks, f, indent=2, ensure_ascii=False)
# index_d2 = faiss.IndexFlatL2(len(d2_embeddings[0]))
# index_d2.add(np.array(d2_embeddings).astype("float32"))
# faiss.write_index(index_d2, "faiss_d2.index")
#
# # D3
# d3_texts = [chunk["text"] for chunk in d3_chunks]
# d3_embeddings = get_openai_embeddings(d3_texts)
# np.save("json/faiss_d3_embeddings.npy", np.array(d3_embeddings))
# with open("json/faiss_d3_metadata.json", "w", encoding="utf-8") as f:
#     json.dump(d3_chunks, f, indent=2, ensure_ascii=False)
# index_d3 = faiss.IndexFlatL2(len(d3_embeddings[0]))
# index_d3.add(np.array(d3_embeddings).astype("float32"))
# faiss.write_index(index_d3, "faiss_d3.index")
#
# print("Successfully embedded and stored D2 and D3 into separate FAISS indexes.")





# from fastapi import FastAPI
# import numpy as np
# import faiss
# import json
# from openai import OpenAI
# from dotenv import load_dotenv
# import os
#
# app = FastAPI()
#
# # ---------- Load OpenAI API Key ----------
# load_dotenv()
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#
# # ---------- Helper: Load FAISS + Metadata ----------
# def load_index_and_metadata(embedding_path, metadata_path):
#     embeddings = np.load(embedding_path)
#     with open(metadata_path, "r", encoding="utf-8") as f:
#         metadata = json.load(f)
#
#     # Normalize embeddings for cosine similarity
#     faiss.normalize_L2(embeddings)
#
#     index = faiss.IndexFlatIP(embeddings.shape[1])
#     index.add(embeddings)
#
#     return index, metadata
#
# # Load D2 and D3 separately
# index_d2, meta_d2 = load_index_and_metadata("json/faiss_d2_embeddings.npy", "json/faiss_d2_metadata.json")
# index_d3, meta_d3 = load_index_and_metadata("json/faiss_d3_embeddings.npy", "json/faiss_d3_metadata.json")
#
# # ---------- Embed Query ----------
# def get_embedding(text: str) -> np.ndarray:
#     response = client.embeddings.create(
#         model="text-embedding-3-small",
#         input=[text]
#     )
#     embedding = np.array(response.data[0].embedding, dtype=np.float32)
#     faiss.normalize_L2(embedding.reshape(1, -1))  # Normalize for cosine sim
#     return embedding.reshape(1, -1)
#
# # ---------- Query Engine ----------
# def search_faiss(source: str, query_text: str, top_k: int = 5):
#     if source.upper() == "D2":
#         index, metadata = index_d2, meta_d2
#     elif source.upper() == "D3":
#         index, metadata = index_d3, meta_d3
#     else:
#         raise ValueError("Invalid source. Choose 'D2' or 'D3'.")
#
#     query_vec = get_embedding(query_text)
#     distances, indices = index.search(query_vec, top_k)
#
#     results = []
#     for i, dist in zip(indices[0], distances[0]):
#         results.append({
#             "text": metadata[i]["text"],
#             "score": float(dist),
#             "source": metadata[i].get("source", "unknown")
#         })
#     return results
#
#
#
# query = "Partial blockage between Liverpool Street and Stratford"
# source = "D3"
#
# results = search_faiss(source, query)
# print("\nTop matching chunks from", source, ":\n")
# for r in results:
#     print(f"Score: {r['score']:.4f}\n→ {r['text']}\n")


#from sentence_transformers import SentenceTransformer
# import numpy as np
# import faiss
# import json

# model = SentenceTransformer('all-mpnet-base-v2')
#
# with open("json/faiss_timetable_chunks.json", "r", encoding="utf-8") as f:
#     chunk_texts = json.load(f)
#
# texts = [item['text'] for item in chunk_texts]
# embeddings = model.encode(texts, convert_to_numpy=True)
#
# # Save embeddings and texts
# np.save("json/faiss_mpnet_embeddings.npy", embeddings)
#
# # Build and save FAISS index
# dimension = embeddings.shape[1]
# index = faiss.IndexFlatL2(dimension)
# index.add(embeddings)
# faiss.write_index(index, "json/faiss_mpnet.index")


# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import List, Dict
# import numpy as np
# import faiss
# from openai import OpenAI
# from dotenv import load_dotenv
# import os
# import re
# import json
#
# app = FastAPI()
# load_dotenv()
# client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
#
# class ContingencyFAISSRequest(BaseModel):
#     location: List[str]
#     type: str
#     time: str = None
#
# # Load FAISS and metadata
# def load_index_and_metadata(embedding_path, metadata_path):
#     embeddings = np.load(embedding_path)
#     with open(metadata_path, "r", encoding="utf-8") as f:
#         metadata = json.load(f)
#     faiss.normalize_L2(embeddings)
#     index = faiss.IndexFlatIP(embeddings.shape[1])
#     index.add(embeddings)
#     return index, metadata
#
# index_d3, meta_d3 = load_index_and_metadata("json/faiss_d3_embeddings.npy", "json/faiss_d3_metadata.json")
#
# def get_embedding(text: str) -> np.ndarray:
#     response = client.embeddings.create(model="text-embedding-3-small", input=[text])
#     embedding = np.array(response.data[0].embedding, dtype=np.float32)
#     faiss.normalize_L2(embedding.reshape(1, -1))
#     return embedding.reshape(1, -1)
#
# def search_faiss(query_text: str, top_k: int = 5):
#     query_vec = get_embedding(query_text)
#     distances, indices = index_d3.search(query_vec, top_k)
#     results = []
#     for i, dist in zip(indices[0], distances[0]):
#         results.append({
#             "score": float(dist),
#             "text": meta_d3[i]["text"]
#         })
#     return results
#
# def parse_metadata_text(text: str) -> dict:
#     flat = {}
#     nested = {
#         "service_schedule": {},
#         "critical_infrastructure": {},
#         "customer_service_staff_deployment": {},
#         "customer_message": {},
#         "electronic_information": {},
#         "internal_message": {}
#     }
#
#     for line in text.splitlines():
#         match = re.match(r"^([^:>]+)(?:>\s*([^:]+))?:\s*(.+)$", line.strip())
#         if match:
#             section = match.group(1).strip().lower()
#             subkey = match.group(2).strip().lower() if match.group(2) else None
#             value = match.group(3).strip()
#
#             if section.startswith("service_schedule"):
#                 nested["service_schedule"][subkey] = try_json_parse(value)
#             elif section.startswith("critical_infrastructure"):
#                 nested["critical_infrastructure"][subkey] = try_json_parse(value)
#             elif section.startswith("customer_service_staff_deployment"):
#                 nested["customer_service_staff_deployment"][subkey] = value
#             elif section.startswith("customer_message"):
#                 nested["customer_message"][subkey] = try_json_parse(value)
#             elif section.startswith("electronic_information"):
#                 nested["electronic_information"][subkey] = try_json_parse(value)
#             elif section.startswith("internal_message"):
#                 nested["internal_message"][subkey] = value
#             else:
#                 flat[section] = value
#
#     return {**flat, **nested}
#
# def try_json_parse(val: str):
#     try:
#         return json.loads(val)
#     except Exception:
#         return val  # fallback to raw string if not parsable
#


# import os
# import json
# import faiss
# import numpy as np
# from openai import OpenAI
# from dotenv import load_dotenv
# import textwrap
#
# RAW_SECTION_E = """
# SECTION E: TRAIN STABLING CONTINGENCY PLANS
# Due to the intensity of the booked service from Ilford Car Sheds any blockage of the depot would result
# in significant service disruption. Below is a contingency plan for arrivals/departures from Ilford in the
# event of the depot being blocked. Note that this plan will need to be agreed with Network Rail TRC and
# MTR Crossrail control before being implemented.
# GE CONTINGENCY PLAN: ILFORD LONDON END EXIT BLOCKED
# MORNING DEPARTURES
# N/A
# AFTERNOON DEPARTURES
# Consideration should be given to requesting MTR Crossrail to make alterations to their services to
# facilitate the reversals in Platform 3 at Seven Kings.
# 5N28 14+35 ICS-LV (8 car 321) – diverted via Seven Kings platform 3 (reverse)
# 5K64 15+15 ICS-LV (4 car 321) – retimed to depart ICS 16+06 to Southend Victoria to attach to IL216
# there (if crew permits). Results in 1K64 15:55 LST – SOV being caped.
# 5N38 15+25 ICS-LV (8 car 321) – diverted via Seven Kings platform 3 (reverse)
# 5F32 15+35 ICS-LV (8 car 317) – retimed to depart ICS 1641 to Shenfield: 1F32 1617 LV-Witham to start
# Shenfield 1641
# 5F36 15+55 ICS-LV (8 car 321) – diverted via Seven Kings plat 3 (reverse)
# 5J44 16+46 ICS-LV (8 car 321) – retimed to depart ICS country end 1728 to Shenfield: 1J44 1722 LV-Southminster to start Shenfield 1746
# 5Y30 16+56 ICS-LV (12 car 360) – retimed to depart ICS country end 1749 to Chelmsford: 1Y30 1738
# LV-Ipswich to start Chelmsford at 1812
# 5A86 18+46 ICS-LV (8 car 321) – diverted via Seven Kings platform 3 (reverse)
# GE CONTINGENCY PLAN: ILFORD COUNTRY END EXIT BLOCKED
# MORNING DEPARTURES
# 5F05 05+18 ICS-Witham (8 car 360) – diverted via Ilford platform 4 (reverse)
# 5J04 05+28 ICS-Shenfield (12 car 321) – reduce to eight cars and diverted via Ilford platform 4 (reverse)
# AFTERNOON DEPARTURES
# N/A
# WA CONTINGENCY PLAN: ILFORD LONDON END EXIT BLOCKED
# If the London end exit of Ilford depot is blocked, look to divert via the country end of the depot and
# reverse in Platform 3 at Seven Kings. This is dependent on sufficient GE driver resource being available
# to route conduct West Anglia drivers.
# Timetable Appendix for Service Disruption
# Including Connectional Policy
# If printed this document is UNCONTROLLED
# APPENDIX to
# MS Section 20 Part 10
# Issue 9
# Date: January 2018
# Page: 20 of 21
# Greater Anglia Author: Operations Control Manager (TG)
# GE CONTINGENCY PLAN: ILFORD LONDON END ENTRY BLOCKED
# Any diversions to alternative stabling points will depend on whether units have essential
# examinations or repairs to be done which will necessitate units reaching Ilford CS if at all
# possible. Trains may reverse at L5088 sig on DEL Seven Kings or in Seven Kings plat 3 (for up to
# 8 cars only). The following gives possible alternative destinations if units not required in ICS or if
# ICS is totally blocked.
# MORNING/AFTERNOON ARRIVALS
# 5V34 0803 ex LV, 0829 ICS (12 car 321) – SV13 driver: divert to Southend Victoria. Another driver
# required for 1F20 1048 Liverpool St-Braintree
# 5V06 08+25 ex LV, 08+51 ICS (8 car 317) – IL5 driver: divert to Colchester/Southend Victoria. Driver is
# DTM instructions after 08:51. Stock balancing required.
# 5V10 08+47 ex LV, 09+12 ICS (12 car 360) – CR45 driver: divert to Colchester. Driver then finished.
# Stock balancing required.
# 5V16 09+07 ex LV, 09+34 ICS (12 car 360) – IL1 driver. Forms 1N20 11:18 LST – CLT and 2F54 13:38
# LST – CET. If crew available divert to Colchester.
# 5V18 09+20 ex LV, 09+44 ICS (8 car 321) – SV8 driver: divert to Southend Victoria, then driver to pass
# back for next working 1K38 11:35 LST – SOV (likely late start incurred on 1K38), unless other driver
# resource available.
# 5V26 10+25 ex LV, 10+49 ICS (12 car 321) – CR4: divert to Colchester. Driver then finished; stock
# balancing required.
# 5V30 11+42 ex LV, 12+09 ICS (8 car 321) – IL6 driver: divert to Colchester/Southend Victoria if crew
# allows.
# Note: Where ‘Stock balancing required’ shown this balancing will depend on the number of
# trains actually being diverted away from ICS and also on the subsequent availability of ICS and
# subsequent requirements for stock examinations and repairs.
# EVENING ARRIVALS
# 5V54 21+07 ex LST, 21+43 ICS (12 car 360) – IL12 driver: stable in Liverpool Street, driver finished.
# Stock balancing required. If known about early enough consider terminating 1Y59 at Colchester and
# stable there. Stock balancing required.
# WA CONTINGENCY PLAN: ILFORD LONDON END EXIT BLOCKED
# If the London end exit of Ilford depot is blocked, look to divert via the country end of the depot and
# reverse in Platform 3 at Seven Kings. This is dependent on sufficient GE driver resource being available
# to route conduct West Anglia drivers.
# If Ilford London End exit is blocked during the day, look to divert 5V22 to Bishops Stortford or Cambridge
# where possible, BE3 driver would then need to travel pass back to Liverpool Street to work 1B60 12:10
# Liverpool Street to Bishops Stortford.
# GE CONTINGENCY PLAN: ILFORD COUNTRY END ENTRY BLOCKED
# MORNING ARRIVALS
# Nil
# EVENING/NIGHT ARRIVALS
# These services can all be diverted to enter ICS London End via Stratford (plat 10A
# """
#
# def main():
#     raw = textwrap.dedent(RAW_SECTION_E).strip()
#     print(f"[DEBUG] RAW_SECTION_E length = {len(raw)} chars")
#     print(f"[DEBUG] RAW_SECTION_E starts with: {raw[:50]!r}")
#
#     if len(raw) < 50:
#         raise RuntimeError("RAW_SECTION_E appears too short or empty! Fix the triple‐quoted block.")
#     # 2) Initialize OpenAI client
#     load_dotenv()
#     api_key = os.getenv("OPENAI_API_KEY")
#     if not api_key:
#         raise RuntimeError("OPENAI_API_KEY must be set")
#     client = OpenAI(api_key=api_key)
#
#     # 3) GPT‐assist: turn raw text into structured JSON
#     prompt = f"""
# You are given a raw “Section E” stabling plan. Split it into sub‐plans. For each:
# - plan_name
# - period (e.g. “MORNING DEPARTURES”)
# - entries: each entry must include:
#     * train_code
#     * departure_time
#     * origin_destination
#     * stock
#     * notes
# Return a JSON array of objects following this schema.
# Here is the text:
# {raw}
# """
#
#     chat = client.chat.completions.create(
#         model="gpt-4o-mini",
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0
#     )
#     content = chat.choices[0].message.content
#     try:
#         structured = json.loads(content)
#     except json.JSONDecodeError:
#         print("GPT output couldn’t be parsed as JSON:")
#         print(chat.choices[0].message.content)
#         return
#
#     # 4) Prepare embeddings
#     texts = [json.dumps(p, ensure_ascii=False) for p in structured]
#     emb_resp = client.embeddings.create(model="text-embedding-3-small", input=texts)
#     embs = np.array([d.embedding for d in emb_resp.data], dtype=np.float32)
#
#     # 5) Build FAISS index
#     faiss.normalize_L2(embs)
#     dim = embs.shape[1]
#     index = faiss.IndexFlatIP(dim)
#     index.add(embs)
#
#     # 6) Save index and metadata
#     os.makedirs("json", exist_ok=True)
#     faiss.write_index(index, "json/faiss_stabling.index")
#     meta = [
#         {"plan_name": p["plan_name"], "period": p["period"], "entries": p["entries"]}
#         for p in structured
#     ]
#     with open("json/faiss_stabling_metadata.json", "w", encoding="utf-8") as f:
#         json.dump(meta, f, ensure_ascii=False, indent=2)
#
#     print("Done: index + metadata written to json/")
#
#
# if __name__ == "__main__":
#     from dotenv import load_dotenv
#
#     main()