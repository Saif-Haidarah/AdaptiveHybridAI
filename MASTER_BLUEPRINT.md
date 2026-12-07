# 📦 المخطط المعماري الموحد والمزامَن آلياً — AdaptiveHybridAI

## 1. ملخص النظام ومسار العمل (Work Process)
- **الواجهة (`docs/`):** تطبيق PWA متكيف يعمل على الجوال والكمبيوتر مع 4 مسارات احتياطية واكتشاف حي للموديلات.
- **البوابة (`api_server.py`):** خادم FastAPI محمي بترويسة `X-Workspace-Token` مع مزامنة مضغوطة GZIP.
- **العقل (`core/cognitive_agent_v2.py`):** يوجه الطلبات تلقائياً للمهارات المناسبة.
- **المختبر (`core/apr_verifier_v2.py`):** ينفذ بايثون في ساندبوكس مع حارس مطابقة المعطيات (`Parameter Fidelity Gate`).

## 2. خريطة الصيانة السريعة
- لتعديل الواجهة: `docs/index.html`, `docs/style.css`, `docs/app.js`
- لتعديل التوجيه والذكاء: `core/cognitive_agent_v2.py`
- لتشغيل الفحص الآلي: `python tests/test_full_architecture.py`

## 3. فهرس الوحدات والدوال البرمجية في المشروع

### `api/index.py`
- **الوصف:** [بوابة Vercel السحابية الدائمة - Serverless Python Gateway] تعمل 24/7 بذاكرة 1GB RAM، تقرأ الأسرار من Vercel Environment Variables، وتدير الاكتشاف الحي للموديلات والاستكمال التلقائي لجميع أجهزتك.
- **Classes:** `ChatPayload`
- **Functions:** `health, chat`

### `api_server.py`
- **الوصف:** [الطبقة 1: خادم الربط الآمن متعدد المسارات والاكتشاف الحي للموديلات] يعتمد على الاكتشاف الديناميكي للموديلات من المزودات (Dynamic Model Discovery) بحيث لا يرتبط بأي اسم موديل ثابت قد يتغير أو يتوقف مستقبلاً.
- **Classes:** `ChatRequest, Chem3DRequest`
- **Functions:** `get_expected_workspace_token, verify_token, health_check, get_live_models, chat_endpoint, chem3d_endpoint`

### `core/__init__.py`

### `core/active_recall_v2.py`
- **Classes:** `ActiveRecallTrainer`

### `core/adaptive_persona.py`
- **الوصف:** [الموجّه التكيفي الذكي - Adaptive Persona & Intent Router] يحدد أسلوب الرد بدقة حسب طبيعة سؤال المستخدم دون فرض قوالب هندسية جامدة.
- **Functions:** `detect_intent, get_dynamic_system_prompt`

### `core/apr_verifier_v2.py`
- **Classes:** `APRCodeVerifier`
- **Functions:** `shrink_counterexample, check_parameter_fidelity`

### `core/cognitive_agent_v2.py`
- **Classes:** `AbstractSkill, SocialContextReader, AutonomousCognitiveAgent`
- **Functions:** `classify_intent_mode, build_adaptive_system_prompt, probe_searxng_availability`

### `core/contracts_v2.py`
- **Classes:** `ExecutionResult, KnowledgeTriplet`

### `core/critical_researcher_v2.py`
- **Classes:** `CriticalEpistemicResearcher`

### `core/design_director_v2.py`
- **Classes:** `CreativeDesignDirector`

### `core/distillation_guard_v2.py`
- **الوصف:** [الطبقة 6: حارس التقطير وتدريب QLoRA الاحترافي - Distillation & QLoRA Guard] يجمع بين بصمة SHA-256 وفحص التشابه الدلالي لمنع تكرار التعلم (Overfitting)، ويطبق أفضل ممارسات QLoRA (All-Linear Targets + Cosine LR + Validation Split).
- **Functions:** `compute_semantic_similarity, check_data_poisoning_safety, register_golden_sample, get_qlora_best_practice_config, evaluate_self_consistency`

### `core/fast_cpu_engine_v2.py`
- **Classes:** `TurboCPUEngine`

### `core/free_reasoning_engine.py`
- **الوصف:** [المنسّق المعرفي الموحد - Unified Free Abstraction & Reasoning Engine] يدير دورة التفكير الكاملة: 1. سحب المفاتيح بأمان من Colab Secrets / Environment. 2. الاكتشاف الحي للموديلات المتاحة (Zero Hardcoded Models). 3. التبديل التلقائي بين المزودات + الاستكمال التسلسلي عند انقطاع التوكن. 4. حفظ السياق التراكمي في STATE.json دون أي قوالب جامدة.
- **Classes:** `FreeAdaptiveReasoner`

### `core/fullstack_architect_v2.py`
- **Classes:** `_TagBalanceParser, MultiStackVerifier, AutoRepairSystemArchitect`

### `core/graph_context_v2.py`
- **Classes:** `MultiHopGraphContextManager`

### `core/in_chat_artifact_v2.py`
- **Functions:** `sanitize_and_harmonize_html, inject_pro_shell, render_artifact_inside_chat, save_active_artifact_for_patching, load_active_artifact`

### `core/ingestion_v2.py`
- **Classes:** `SmartIngestionOrchestrator`

### `core/lora_trainer_v2.py`
- **Functions:** `build_distillation_samples_from_triplets, run_fast_lora_speedrun`

### `core/memory_engine.py`
- **Classes:** `MemoryGuardrailDecision, SixLayerMemoryStore`
- **Functions:** `evaluate_memory_guardrail, persist_memory_to_state`

### `core/office_data_v2.py`
- **Classes:** `OfficeAndDataEngine`

### `core/project_planner_v2.py`
- **Classes:** `ImmuneAntiPatternGuard, HierarchicalProjectPlanner`

### `core/providers.py`
- **Classes:** `ProviderSpec`
- **Functions:** `rank_reference_chunks, get_colab_secret, discover_chat_models, compress_prompt_with_references, list_configured_free_providers, select_provider_for_task, call_gemini_with_model_fallback, call_openai_compatible_with_fallback, execute_provider_step`

### `core/responsive_ui_guard_v2.py`
- **Classes:** `ResponsiveLayoutAuditor`

### `core/secure_research_v2.py`
- **Functions:** `is_public_safe_url, sanitize_web_text, safe_fetch_and_research`

### `core/stem_3d_chem_v2.py`
- **Classes:** `ChemistryAnd3DEngine`

### `core/stem_bench_v2.py`
- **Classes:** `SystematicStemLab`

### `core/stem_tutor_v2.py`
- **Classes:** `AdvancedDataAnalyzer, AdaptiveStemTutorOrchestrator`

### `core/storage_and_telemetry.py`
- **الوصف:** [الطبقة 3: التخزين وقياس العتاد] الحفظ الذري الآمن لحالة النظام STATE.json وقياس موارد الجهاز.
- **Functions:** `measure_hardware, save_state_atomic, load_state`

### `core/triplet_extractor_v2.py`
- **Functions:** `ingest_and_distill_triplets`

### `core/triplet_memory_v2.py`
- **Classes:** `PriorityTripletStore`
- **Functions:** `rank_triplets_hybrid`

### `core/ui_exporter_v2.py`
- **Functions:** `export_ergonomic_ui_bundle`

### `core/ui_hypothesis_tester.py`
- **Functions:** `verify_interactive_ui_hypothesis`

### `core/vocab_surgery_v2.py`
- **Functions:** `extract_frequent_arabic_tokens, expand_qwen_arabic_vocab_smart`

### `core/voice_thought_v2.py`
- **Classes:** `LightweightVoiceBridge`

### `core/web_research.py`
- **Functions:** `score_source_trust, expand_search_queries, chunk_text_with_source, fetch_url_chunks_lazy, query_searxng_lazy`

### `main_workspace.py`
- **Classes:** `AdaptiveWorkspaceHub`

### `tests/test_full_architecture.py`
- **Functions:** `audit_dead_code_and_imports, run_all_layer_tests`

### `tools/pack_for_ai.py`
- **الوصف:** أداة تغليف سياق المشروع في ملف واحد (AI_HANDOFF_CONTEXT.md) لتقديمه لأي نموذج ذكاء اصطناعي للتقييم أو التطوير دون تشتت.
- **Functions:** `generate_handoff_bundle`
