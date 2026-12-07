from __future__ import annotations
def classify_intent_mode(message: str) -> str:
    msg = message.strip().lower()
    greetings = {"مرحبا", "مرجبا", "اهلا", "أهلا", "السلام عليكم", "هلا", "hi", "hello"}
    if len(msg.split()) <= 4 and any(g in msg for g in greetings):
        return "casual_greeting"
    if any(k in msg for k in ["فلسف", "حرية", "إرادة", "الوعي", "أخلاقي", "حتمي", "منطق", "معضلة"]):
        return "philosophy_logic"
    if any(k in msg for k in ["كود", "بايثون", "معادلة", "هندس", "خوارزم", "احسب", "محاكاة", "python", "scipy"]):
        return "stem_engineering"
    return "general_analytical"

def build_adaptive_system_prompt(message: str) -> str:
    mode = classify_intent_mode(message)
    if mode == "casual_greeting":
        return "أجب بترحيب طبيعي، ودود، ومختصر في سطرين فقط دون أي قوالب أكاديمية أو أكواد برمجية."
    if mode == "philosophy_logic":
        return (
            "أنت مفكر ومحلل منطقي صارم. عالج الأسئلة الفلسفية بتحليل استنتاجي عميق ومباشر دون حشو، "
            "وممنوع تماماً كتابة أكواد برمجية أو مخططات Mermaid إلا إذا طلب المستخدم ذلك صراحة."
        )
    if mode == "stem_engineering":
        return (
            "أنت مهندس وعالم دقيق. قدّم الشرح الرياضي والبرمجي خطوة بخطوة مع كود Python قابل للتحقق عند الحاجة."
        )
    return "أجب بوضوح، عمق، ومباشرة على قدر السؤال دون فرض قوالب جامدة."

"""
[الطبقة 1: العقل والموجه الذكي]
الموجه المعرفي (AutonomousCognitiveAgent) الذي يقرأ السياق ويختار المهارات ويدير الساندبوكس وحارس المعطيات.
"""
from dataclasses import dataclass
import re
from pathlib import Path
from typing import Any, Callable

from core.apr_verifier_v2 import APRCodeVerifier, check_parameter_fidelity
from core.critical_researcher_v2 import CriticalEpistemicResearcher
from core.in_chat_artifact_v2 import render_artifact_inside_chat, save_active_artifact_for_patching, load_active_artifact
from core.fullstack_architect_v2 import AutoRepairSystemArchitect
from core.graph_context_v2 import MultiHopGraphContextManager
from core.stem_bench_v2 import SystematicStemLab
from core.stem_tutor_v2 import AdaptiveStemTutorOrchestrator
from core.triplet_extractor_v2 import ingest_and_distill_triplets

@dataclass
class AbstractSkill:
    name: str
    description: str
    execute: Callable[..., Any]


def probe_searxng_availability(state_path: Path, explicit_url: str | None = None) -> str | None:
    """
    يكتشف تلقائياً هل خادم SearXNG نشط ومتاح أم لا (خلال 1.5 ثانية) دون إزعاج المستخدم.
    """
    from urllib import request
    from core.providers import get_colab_secret
    from core.storage_and_telemetry import load_state

    candidates: list[str] = []
    if explicit_url and explicit_url.strip():
        candidates.append(explicit_url.strip())

    secret_url = get_colab_secret("SEARXNG_URL")
    if secret_url:
        candidates.append(secret_url)

    state = load_state(state_path, default_state={})
    saved_url = state.get("searxng_url")
    if saved_url:
        candidates.append(str(saved_url))

    # فحص المنفذ المحلي الافتراضي كخيار أخير
    candidates.append("http://127.0.0.1:8080")

    seen: set[str] = set()
    for base in candidates:
        clean = base.rstrip("/")
        if not clean or clean in seen:
            continue
        seen.add(clean)
        try:
            req = request.Request(f"{clean}/search?q=ping&format=json", method="GET")
            with request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    return clean
        except Exception:
            continue
    return None


class SocialContextReader:
    @staticmethod
    def read_social_vibe(text: str) -> dict[str, str]:
        lower = text.lower()
        if re.search(r"(خطرت|فكرة|تخيل|لو سوينا|شرايك|مجنونة|ايش رايك|what if)", lower):
            return {
                "vibe": "brainstorming_excited",
                "tone_instruction": "المستخدم في حالة عصف ذهني؛ تفاعل معه بروح إيجابية، قدّر فكرته، ثم اختبرها نقدياً وهندسياً بوضوح.",
            }
        if re.search(r"(مو راضي|مشكلة|خطأ|تعبت|عالق|بسرعة|مستعجل|خرب|error|stuck)", lower):
            return {
                "vibe": "troubleshooting_focused",
                "tone_instruction": "المستخدم يواجه عقبة أو يريد حلاً سريعاً؛ كن داعماً ومباشراً وادخل في صلب الحل فوراً.",
            }
        return {
            "vibe": "curious_conversational",
            "tone_instruction": "المستخدم يتحاور بعفوية وفضول معرفي؛ خاطبه بأسلوب طبيعي، دافئ، وواضح يجمع بين الفهم العميق والبساطة.",
        }

class AutonomousCognitiveAgent:
    def __init__(self, state_path: Path, ui_output_dir: Path) -> None:
        self.state_path = state_path
        self.ui_output_dir = ui_output_dir
        self.tutor = AdaptiveStemTutorOrchestrator(state_path=state_path, ui_output_dir=ui_output_dir)
        self.context_mgr = MultiHopGraphContextManager(state_path=state_path)
        self.verifier = APRCodeVerifier(state_path=state_path)
        self.stem_lab = SystematicStemLab(state_path=state_path)
        self.architect = AutoRepairSystemArchitect(state_path=state_path, ui_output_dir=ui_output_dir)
        self.critical_researcher = CriticalEpistemicResearcher(state_path=state_path)
        self.skills = self._register_abstract_skills()

    def _register_abstract_skills(self) -> dict[str, AbstractSkill]:
        return {
            "web_ingestion": AbstractSkill(
                name="web_ingestion",
                description="استخلاص المعرفة من الروابط وتحويلها لثلاثيات",
                execute=lambda url, topic: ingest_and_distill_triplets(query=topic, state_path=self.state_path, url=url),
            ),
            "critical_adversarial_research": AbstractSkill(
                name="critical_adversarial_research",
                description="البحث عن الطرف المؤيد والمعارض وتحليل دوافع المصادر وتقييم حججها",
                execute=lambda idea, sx_url, srcs: self.critical_researcher.investigate_and_abstract(
                    idea=idea, searxng_url=sx_url, candidate_sources=srcs
                ),
            ),
            "hypothesis_sandbox": AbstractSkill(
                name="hypothesis_sandbox",
                description="تجريب الأفكار والمعادلات والأكواد عملياً للتأكد هل تضبط أم لا",
                execute=lambda code, test: self.verifier.run_isolated_test(code, test, request_id="cognitive_experiment"),
            ),
            "fullstack_builder": AbstractSkill(
                name="fullstack_builder",
                description="بناء وتكامل أنظمة برمجية وواجهات متوازنة",
                execute=lambda req, local: self.architect.build_and_verify_system(req, prefer_local=local),
            ),
            "deep_reasoning": AbstractSkill(
                name="deep_reasoning",
                description="التحليل المنطقي العميق والشرح المتدرج",
                execute=lambda q, local: self.tutor.ask_deep_tutor(q, prefer_local=local),
            ),
        }


    def infer_intent_and_plan(self, spontaneous_input: str, has_external_sources: bool = False) -> dict[str, Any]:
        text = spontaneous_input.strip()
        lower = text.lower()
        selected_skills: list[str] = ["social_context_reader"]

        urls = re.findall(r"https?://\S+", text)
        if urls:
            selected_skills.append("web_ingestion")

        # تفعيل التفكير النقدي والبحث عن الطرف المعارض عند التحقق أو مقارنة الأفكار أو وجود مصادر
        needs_critical = has_external_sources or bool(
            re.search(r"(تأكد|تحقق|مصادر|دليل|معارض|عيوب|مقارنة|حقيقة|صحيح|verify|critique|pros and cons|evidence|bias)", lower)
        )
        if needs_critical:
            selected_skills.append("critical_adversarial_research")

        is_experiment = bool(re.search(r"(يضبط|جرب|اختبر|تختبر|نختبر|محاكاة|لو سوينا|هل ينفع|تجربة|simulate|simulation|try|test|experiment|what if)", lower))
        if is_experiment:
            selected_skills.append("hypothesis_sandbox")

        existing_artifact = load_active_artifact(self.state_path)
        is_patch = bool(existing_artifact) and bool(re.search(r"(عدل|غير|اضف|لون|زر|حجم|فقط|جزئية|patch|modify|update|change)", lower))
        is_sci_sim = bool(re.search(r"(محاكي|رسم|svg|canvas|html|واجهة تفاعلية|simulator|visualizer)", lower))
        is_build = (not is_sci_sim) and (is_patch or bool(re.search(r"(ابني|صمم|واجهة|صفحة|موقع|نظام|react|sql|fullstack|build|create app)", lower)))
        if is_build:
            selected_skills.append("fullstack_builder")
        else:
            selected_skills.append("deep_reasoning")

        social_state = SocialContextReader.read_social_vibe(text)
        return {
            "urls": urls,
            "needs_critical": needs_critical,
            "is_experiment": is_experiment,
            "is_sci_sim": is_sci_sim,
            "is_build": is_build,
            "social_vibe": social_state["vibe"],
            "tone_instruction": social_state["tone_instruction"],
            "planned_skills": selected_skills,
        }



    def _scan_code_blueprint(self, partial_code: str) -> str:
        """يمسح الكود المقطوع ليستخرج العناصر المعرّفة ويفهم أين وصلت الخطة."""
        ids = re.findall(r'id=["\']([^"\']+)["\']', partial_code)
        funcs = re.findall(r'(?:function|def)\s+([a-zA-Z0-9_]+)', partial_code)
        vars_defined = re.findall(r'(?:const|let|var)\s+([a-zA-Z0-9_]+)', partial_code)
        
        summary = []
        if ids: summary.append(f"Defined HTML IDs: {', '.join(ids[:12])}")
        if funcs: summary.append(f"Defined Functions: {', '.join(funcs[:8])}")
        if vars_defined: summary.append(f"Defined JS Vars: {', '.join(vars_defined[:12])}")
        return " | ".join(summary) if summary else "Basic structure started"

    def _is_code_incomplete(self, text: str) -> bool:
        low = text.lower()
        if ("<html" in low or "<!doctype" in low or "<body" in low) and "</html>" not in low:
            return True
        if "<script" in low and "</script>" not in low:
            return True
        if text.count("```") % 2 != 0:
            return True
        if text.count("{") > text.count("}") + 1:
            return True
        return False

    def _auto_continue_if_truncated(self, text: str, prefer_local: bool = False, max_hops: int = 3) -> str:
        combined = text
        for hop in range(1, max_hops + 1):
            if not self._is_code_incomplete(combined):
                break

            blueprint = self._scan_code_blueprint(combined)
            tail_anchor = combined[-280:]
            handoff_local = not prefer_local if hop == 2 else prefer_local

            resume_prompt = (
                f"[SMART RESUME - STEP {hop}]\n"
                f"Blueprint Scan: {blueprint}\n"
                "انقطع الكود في المنتصف. أكمل كتابة الكود مباشرة من آخر حرف توقف عنده "
                "حتى تغلق جميع الدوال ووسم </script> و </body> و </html> بدون أي مقدمات أو تكرار:\n\n"
                f"...{tail_anchor}"
            )
            cont_res = {'answer': self._generate_direct_simulation(resume_prompt, prefer_local=False)}
            addition = cont_res.get("answer", "").strip()
            if not addition:
                break

            addition = re.sub(r"^```(?:html|javascript|js|python)?\s*", "", addition, flags=re.IGNORECASE)
            addition = re.sub(r"\s*```$", "", addition)
            combined = combined + "\n" + addition
        return combined


    def _generate_direct_simulation(self, sim_prompt: str, prefer_local: bool = False) -> str:
        from core.providers import get_colab_secret
        strict_sys = "You are an expert Physics & Engineering UI developer. Output ONLY clean, complete, working HTML/SVG/JS code inside ```html ... ``` with zero introductory text or essays."
        api_key = get_colab_secret("GEMINI_API_KEY") or get_colab_secret("GOOGLE_API_KEY")
        if api_key and not prefer_local:
            try:
                from google import genai
                from google.genai import types
                client = genai.Client(api_key=api_key)
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=sim_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=strict_sys,
                        temperature=0.15,
                        max_output_tokens=2400,
                    ),
                )
                if resp and resp.text:
                    return resp.text.strip()
            except Exception:
                pass
        fallback = self.tutor.ask_deep_tutor(f"{strict_sys}\n\n{sim_prompt}", prefer_local=prefer_local)
        return fallback.get("answer", "")

    def chat(
        self,
        user_message: str,
        deep_thinking: bool = True,
        prefer_local: bool = False,
        searxng_url: str | None = None,
        candidate_sources: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        known_triplets = self.context_mgr.retrieve_2hop_knowledge(user_message, max_chars=400)
        has_knowledge_gap = len(known_triplets.splitlines()) < 2
        active_searxng = probe_searxng_availability(self.state_path, explicit_url=searxng_url)

        has_sources = bool(active_searxng or candidate_sources)
        plan = self.infer_intent_and_plan(user_message, has_external_sources=has_sources)

        should_run_web_search = bool(active_searxng) and (has_knowledge_gap or plan["needs_critical"])
        if not should_run_web_search and not candidate_sources:
            plan["needs_critical"] = False

        execution_trace: list[str] = [
            f"الذكاء الاجتماعي والسياقي: {plan['social_vibe']}",
            f"مستشعر البحث (SearXNG): {'متاح 🟢' if active_searxng else 'غير نشط ⚪'} | فجوة معرفية: {'نعم' if has_knowledge_gap else 'لا (مغطى من الذاكرة)'}",
        ]

        for u in plan["urls"]:
            self.skills["web_ingestion"].execute(u, user_message[:60])
            execution_trace.append(f"تم استيعاب الرابط وتقطيره في الذاكرة: {u}")

        nl = chr(10)
        adversarial_brief = ""

        if plan["needs_critical"]:
            crit_report = self.skills["critical_adversarial_research"].execute(
                user_message, active_searxng, candidate_sources
            )
            queries = crit_report.get("dialectical_queries", {})
            exam = crit_report.get("critical_examination", {})
            audits = exam.get("audits", [])

            accepted_notes = [
                f"- [{a['verdict']} | Score={a['critical_score']}] {a['url']}: {', '.join(a['reasons'])}"
                for a in audits if a["verdict"] != "Low_Credibility_Rejected"
            ]
            rejected_count = sum(1 for a in audits if a["verdict"] == "Low_Credibility_Rejected")
            execution_trace.append(
                f"⚖️ التحليل النقدي: قُبل {len(accepted_notes)} مصادر، ورُفض {rejected_count} لضعف المصداقية/التحيز التجاري."
            )

            adversarial_brief = (
                "=== Dialectical & Motive Analysis Context ===" + nl +
                f"Supportive Angle Query: {queries.get('supportive', '')}" + nl +
                f"Counter-Argument / Limitations Query: {queries.get('critical_limits', '')}" + nl +
                (nl.join(accepted_notes) if accepted_notes else "No external snippets; generate balanced Pro vs Con arguments internally.") + nl + nl
            )

        if deep_thinking:
            thinking_directive = (
                "[DEEP THINKING + ADVERSARIAL REASONING MODE]" + nl +
                f"Social & Tone Guidance: {plan['tone_instruction']}" + nl +
                "1) حلل الدوافع والتحيزات المحتملة لأي مصدر أو فكرة." + nl +
                "2) اعرض **حجج الطرف المؤيد (Supporting Evidence)** مقابل **حجج الطرف المعارض والقيود (Counter-Arguments & Edge Cases)** بموضوعية." + nl +
                "3) إذا كانت فكرة برمجية أو رياضية، اكتب كود Python للتحقق منها عملياً داخل ```python ... ```." + nl +
                "4) استخلص الحكم النهائي المتوازن بالعربية مع الإبقاء على المصطلحات والكود بالإنجليزية." + nl + nl
            )
        else:
            thinking_directive = (
                "[FAST INTUITIVE + SOCIAL MODE]" + nl +
                f"Social & Tone Guidance: {plan['tone_instruction']}" + nl +
                "أجب بوضوح ومباشرة مع ذكر أهم نقطة مؤيدة وأهم قيد معارض باختصار." + nl + nl
            )

        enriched_query = f"{thinking_directive}{adversarial_brief}حديث المستخدم العفوي:{nl}{user_message}"

        if plan.get("is_sci_sim"):
            final_answer = self._generate_direct_simulation(user_message, prefer_local=prefer_local)
            status = "SimulationGenerated"
        elif plan["is_build"]:
            res = self.skills["fullstack_builder"].execute(enriched_query, prefer_local)
            final_answer = res.get("answer", "")
            status = res.get("status", "Completed")
        else:
            res = self.skills["deep_reasoning"].execute(enriched_query, prefer_local)
            final_answer = res.get("answer", "")
            status = res.get("status", "Completed")

        # تشغيل الساندبوكس دائماً عند وجود تجربة أو محاكاة لطباعة stdout الحقيقي
        if plan["is_experiment"] and final_answer:
            code_match = re.search(r"```python\s*(.*?)\s*```", final_answer, flags=re.DOTALL)
            if code_match:
                exp_code = code_match.group(1).strip()
                sbx_res = self.skills["hypothesis_sandbox"].execute(
                    exp_code, "import runpy; runpy.run_path('solution.py', run_name='__main__')"
                )
                actual_out = sbx_res.output.get("stdout", "").strip()
                has_logical_fail = bool(re.search(r"\b(FAILED|False|AssertionError)\b", actual_out))
                if sbx_res.ok and not has_logical_fail:
                    execution_trace.append(f"✅ تم تجريب الفكرة واجتازت جميع البراهين في الساندبوكس! ناتج التشغيل: {actual_out}")
                elif sbx_res.ok and has_logical_fail:
                    execution_trace.append(f"⚠️ الساندبوكس اكتشف فشل أحد البراهين الذاتية في المخرجات:\n{actual_out}")
                else:
                    fix_prompt = f"الكود التالي فشل في الساندبوكس بسبب: {sbx_res.errors}. أعد كتابة بلوك ```python ... ``` مصححاً فقط:{nl}{exp_code}"
                    fix_res = self.skills["deep_reasoning"].execute(fix_prompt, prefer_local)
                    fix_match = re.search(r"```python\s*(.*?)\s*```", fix_res.get("answer", ""), flags=re.DOTALL)
                    if fix_match:
                        retest = self.skills["hypothesis_sandbox"].execute(
                            fix_match.group(1).strip(), "import runpy; runpy.run_path('solution.py', run_name='__main__')"
                        )
                        if retest.ok:
                            actual_out = retest.output.get("stdout", "").strip()
                            execution_trace.append(f"🛠️ تم اكتشاف خطأ وإصلاحه ذاتياً! ناتج التشغيل: {actual_out}")
                        else:
                            execution_trace.append(f"⚠️ ملاحظة من الساندبوكس: {retest.errors}")

        return {
            "status": status,
            "deep_thinking": deep_thinking,
            "social_vibe": plan["social_vibe"],
            "planned_skills": plan["planned_skills"],
            "trace": execution_trace,
            "answer": final_answer,
        }
