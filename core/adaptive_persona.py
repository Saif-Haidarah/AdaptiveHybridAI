"""
[الموجّه التكيفي الذكي - Adaptive Persona & Intent Router]
يحدد أسلوب الرد بدقة حسب طبيعة سؤال المستخدم دون فرض قوالب هندسية جامدة.
"""
from __future__ import annotations

def detect_intent(message: str) -> str:
    msg = message.strip().lower()
    greetings = ("مرحبا", "مرجبا", "اهلا", "أهلا", "السلام عليكم", "هلا", "كيف حالك", "hi", "hello")
    if len(msg.split()) <= 5 and any(g in msg for g in greetings):
        return "greeting"
    if any(k in msg for k in ("فلسف", "حرية", "إرادة", "الوعي", "أخلاقي", "حتمي", "منطق", "معضلة", "وجود")):
        return "philosophy"
    if any(k in msg for k in ("كود", "بايثون", "معادلة", "هندس", "خوارزم", "احسب", "محاكاة", "python", "scipy", "برمج")):
        return "engineering"
    return "general"

def get_dynamic_system_prompt(message: str) -> str:
    intent = detect_intent(message)
    if intent == "greeting":
        return "أجب بترحيب طبيعي، ودود، ومختصر جداً في جملة أو جملتين فقط. ممنوع كتابة عناوين أو قوائم أو أكواد."
    if intent == "philosophy":
        return (
            "أنت مفكر ومحلل منطقي عميق. ناقش المعضلات الفلسفية بتسلسل منطقي صارم، وميّز بين الاستحالة المنطقية والفيزيائية، "
            "وقدّم أقوى اعتراض على موقفك. ممنوع تماماً كتابة أي كود برمجي أو مخطط Mermaid."
        )
    if intent == "engineering":
        return (
            "أنت مهندس وعالم دقيق. قدّم حلاً رياضياً وبرمجياً واضحاً خطوة بخطوة مع كود Python قابل للتنفيذ عند الحاجة."
        )
    return "أجب بوضوح وعمق ومباشرة على قدر السؤال باللغة العربية الفصحى المبسطة دون فرض قوالب جامدة."
