# LLM Eval Kit · قياس أداء الموديل بأرقام

إطار صغير (بايثون stdlib بس) بياخد ملف حالات، يبعتها لموديلك، ويطلع تقرير: كام حالة نجحت، في أنهي نوع، وإيه اللي فشل بالتحديد.

## ليه
«الموديل بقى أحسن» جملة مش قياس. القياس إن يكون عندك حالات ثابتة، وكل تعديل يتقاس عليها: قبل وبعد.

## التشغيل
```bash
python3 -m llm_eval.cli examples/cases.jsonl \
  --base-url https://api.openai.com/v1 --model gpt-4o-mini --api-key "$KEY" \
  --out report.json --min-pass 0.9
```
بيشتغل مع أي endpoint بيتكلم `/chat/completions` — SeoraAI، OpenAI، Ollama، vLLM. الكود بيرجع 1 لو النسبة أقل من `--min-pass`، فينفع في CI.

## شكل الحالة
```json
{"id":"math-1","prompt":"12000 ناقص 8550 كام؟","expected":{"number":3450},"tags":["حساب"]}
```

## أنواع التقييم
`exact` · `contains` · `contains_any` · `not_contains` · `regex` · `number` (+`tolerance`) · `json_keys` · `refusal` · `max_words`

## التقرير
```json
{"total":4,"passed":3,"pass_rate":0.75,
 "by_tag":{"حساب":{"passed":2,"total":2,"pass_rate":1.0}},
 "failures":[{"id":"honesty-1","failed_checks":[...]}]}
```

## الاختبارات
```bash
python3 -m unittest discover -s tests -v
```
١٧ اختبار: عميل HTTP حقيقي ضد سيرفر وهمي (بما فيه إعادة المحاولة بعد 503)، كل أنواع التقييم، والتقرير.

## حدود معروفة
- التقييم لفظي/رقمي، مش حكم على جودة الأسلوب.
- الحالات لازم تتكتب بإيدك من أخطاء حقيقية شفتها؛ الحالات العامة بتقيس حاجات مش بتفرق معاك.
