# Adaptive Hybrid AI (منظومة الذكاء الهجين التكيفي)

منظومة ذكاء اصطناعي هجينة (سحابية + محلية) مصممة للبحث العلمي، النمذجة الهندسية والفيزيائية، الاستدلال الفلسفي والمنطقي، وبناء المحاكيات التفاعلية.

## البنية المعمارية (6 طبقات متكاملة)
1. **القيادة والتوجيه (`main_workspace.py`, `cognitive_agent_v2.py`):** اختيار المهارات تلقائياً وتنسيق سير العمل.
2. **المزودات والأمان (`providers.py`, `secure_research_v2.py`, `web_research.py`):** ربط مجاني بـ Gemini/Qwen مع حماية SSRF ومقاومة حقن الأوامر.
3. **الذاكرة المعرفية (`memory_engine.py`, `triplet_memory_v2.py`, `graph_context_v2.py`):** ذاكرة سداسية الطبقات ومخزن ثلاثيات معرفية لتقليل استهلاك التوكنز.
4. **المختبر وحارس الدقة (`apr_verifier_v2.py`, `stem_tutor_v2.py`):** ساندبوكس تنفيذ بايثون معزول مع حارس مطابقة المعطيات (`Parameter Fidelity Gate`).
5. **المخرج الفني والمحاكاة 3D (`design_director_v2.py`, `in_chat_artifact_v2.py`):** توليد محاكيات فيزيائية وكيميائية ثلاثية الأبعاد متكيفة مع جميع الشاشات.
6. **التقارير المكتبية والتطوير (`office_data_v2.py`, `active_recall_v2.py`):** إنتاج تقارير Word و Excel احترافية.

## التشغيل السريع
```python
import main_workspace

hub = main_workspace.AdaptiveWorkspaceHub()
reply = hub.think("اختبر معادلة المقذوفات مع مقاومة الهواء", deep_thinking=True)
print(reply["answer"])
```

## الاختبارات الآلية
```bash
python tests/test_full_architecture.py
```
