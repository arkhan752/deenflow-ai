# Active policy amendment — 4 December 2026 IST

Owner-directed VERBATIM_URDU mode supersedes earlier mandatory Roman Urdu transliteration provisions. Slides 2 and 3 reproduce complete selected source records in their original Arabic/Urdu scripts, without rewriting, shortening, normalization or transliteration. Roman Urdu remains the language for original introductions, explanations, applications, captions and labels. Source fields, footnotes, attribution, version and provider notices must remain attached. No commercial/affiliate promotion. Existing public republication terms are conditional; do not confuse them with unrestricted rights. Roman conversion candidates and dictionary workflow are inactive, not approved. All publication remains DRY_RUN; rendering, source notices and editorial review gates still apply. See config/verbatim_evidence.json and docs/verbatim-mode-audit.md for the active scope and verified status.

# DeenFlow AI — Master Rulebook

**Nuskha:** 1.1  
**Tareekh:** 3 December 2026  
**Maqsad:** India, Pakistan aur Bangladesh ke liye mustanad, asaan Roman Urdu mein paanch-slide Instagram carousel tayyar karna.

---

## 0. Bunyadi faisla aur production status

DeenFlow AI ka pehla usool yeh hai: **Deeni matn ki hifazat, licence ki pabandi aur daleel ki durusti, posting ki raftaar se zyada aham hain.**

System sirf us waqt post publish karega jab tamam deeni, zubani, huqooq, design aur Meta API checks pass hon. Kisi aik lazmi check ke fail hone par post rok di jayegi.

### Maujooda source-rights status

- **Tanzil Arabic Quran text:** shart ke saath istemal ki ijazat zahir hai: matn bilkul verbatim rahe, Tanzil ka source aur link diya jaye, aur copyright notice saath rakha jaye.
- **QuranEnc Urdu tarjuma:** QuranEnc ki website par republication ki sharaait mein matn mein tabdeeli, izafa ya kami mana hai; source, publisher, version aur transcript information dena aur nayi version lena zaroori hai. Roman-script rendering ki wazeh ijazat in sharaait mein nazar nahin aati.
- **HadeethEnc Urdu tarjuma:** HadeethEnc bhi matn mein tabdeeli, izafa ya kami se mana karta hai aur source, version aur update ki sharaait rakhta hai. Roman-script rendering ki wazeh ijazat aam terms mein bayan nahin.
- **Nateeja:** QuranEnc aur HadeethEnc ke Urdu matn ko Roman Urdu mein dikhana tab tak **BLOCKED** rahega jab tak rights-holder se likhi hui ijazat na mil jaye jo khaas taur par Urdu-to-Roman transliteration, social-media republication aur zaroorat ke mutabiq commercial use ko cover kare. Sirf download ya republication ka lafz transliteration ki ijazat sabit nahin karta.

Is liye is rulebook ke saath diya gaya JSON configuration default taur par `publishing.enabled = false` rakhta hai. Rights approval milne aur record mein save hone ke baad hi isay enable kiya ja sakta hai.

## 1. DeenFlow AI ki zimmedari aur hudood

### 1.1 System kya karega

1. Approved topic pool se munasib topic chunega.
2. Tanzil se Quran ka Arabic matn aur QuranEnc ya kisi doosre approved source se Urdu tarjuma ka record hasil karega.
3. HadeethEnc se Hadith ka Urdu matn, source metadata, reference aur grading hasil karega.
4. Sirf approved transliteration engine se Urdu script ko Roman script mein tabdeel karega.
5. Roman Urdu mein apni mukhtasar wazahat, dono daleelon ka rabt aur rozmarrah amal ka draft banayega.
6. Har gate pass hone par bilkul paanch slides render karega.
7. Instagram ke official publishing flow se post karega aur result D1 mein save karega.

### 1.2 System kya nahin karega

- Quran ya Hadith ka naya matn, tarjuma, reference, narrator, collection ya grading khud se nahin banayega.
- AI ko mufti, muhaddith, mufassir ya source publisher ka badal nahin samjhega.
- Hadith ki grading khud nahin karega; na hi model ki rai ko grading samjhega.
- Kisi source ke tarjume ko apne alfaaz mein badal kar usi source ki taraf mansoob nahin karega.
- Ikhtilafi fiqhi masail, halal/haram ke fatwe, aqeede ke nazuk masail ya kisi par takfir jaisi baat baghair mu'tabar ilmiyati tasdeeq ke publish nahin karega.
- Sirf engagement, trending audio, likes ya reach ki wajah se deeni mazmoon ko sensational nahin banayega.

### 1.3 Tarjeeh ka tartib

1. Quran aur Hadith ke asal matn ki hifazat.
2. Source licence aur republication rights.
3. Hadith ki source-based sahih grading.
4. Hawale aur ma'ni ki durusti.
5. Roman Urdu aur zubani pabandi.
6. Paanch-slide format aur design.
7. Schedule aur publishing speed.

Agar do rules mein takraar ho to upar wala rule neeche wale par muqaddam hoga.

## 2. Zubaan aur Roman Urdu policy

### 2.1 Lazmi zubaan

- Har title, heading, wazahat, caption, CTA, chart label, alt text aur slide copy asaan Roman Urdu mein hogi.
- Jumlay India, Pakistan aur Bangladesh ke aam Urdu samajhne walay log asani se parh saken.
- Lehja narm, adab wala, seedha aur ghair-sensational hoga.
- English technical names, API identifiers, source/collection ke asal titles aur bibliographic references zaroorat par apni asal Latin spelling mein reh sakte hain.

### 2.2 Mana shuda zubaan

- Devanagari Hindi kisi bhi slide, caption, chart, alt text ya post copy mein nahin hogi.
- English paragraphs ya English mein likhi hui wazahat nahin hogi.
- English source title ya technical identifier ko English paragraph banane ki ijazat nahin samjha jayega.
- Arabic Quran matn ke ilawa ghair-zaroori Arabic/Urdu script slide copy mein nahin hogi, kyun ke audience rendering Roman Urdu hai.

### 2.3 Roman Urdu ka mayar

- Roman Urdu, Urdu tarjume ki sirf script transliteration hogi; naya tarjuma ya paraphrase nahin.
- Alfaaz ki tartib, ma'ni, jumlay ki had aur asal punctuation ko jitna mumkin ho source ke mutabiq rakha jayega.
- Transliteration ka ek documented mapping profile hoga; har post mein spelling style badli nahin jayegi.
- AI model ko Quran ya Hadith ka Roman Urdu version generate karne ka ikhtiyar nahin hoga.
- Approved deterministic transliterator ke baad output ko insan ya approved linguistic reviewer se sample-check karwaya jayega. Kisi lafz mein ma'ni ya lafzi tabdeeli mile to item reject hoga.
- Jab tak transliteration rights aur approved mapping dono available na hon, translation aur Hadith slide generation band rahegi.

## 3. Source of truth aur content provenance

Har source record ke saath kam az kam yeh fields save hon:

- Source platform ka naam aur canonical URL.
- Source record ID ya API key.
- Edition, dataset/build version aur translation version.
- Translator ka poora naam, agar source deta ho.
- Publisher ya supervising body, agar source deta ho.
- Licence/terms URL aur licence ka exact naam ya custom terms.
- Ijazat ka scope: copy, social media, commercial, script transliteration, formatting, adaptation.
- Attribution ka exact required text.
- Source se hasil karne ki tareekh aur waqt.
- Raw response ya downloaded source file ka checksum.
- Aakhri rights review ki tareekh aur reviewer.

Source metadata ka koi lazmi hissa missing ho to post hold hogi. AI kisi missing metadata ko poora nahin karega.

## 4. Quran policy

### 4.1 Arabic matn

- Primary source Tanzil Project hoga.
- Surah number, ayah number aur Arabic string source record se seedha li jayegi.
- Arabic string ko edit, normalize, retype, spell-correct, simplify, punctuate, diacritics remove, diacritics add ya kisi bhi tarah mutate nahin kiya jayega.
- Database mein original UTF-8 string ko immutable field mein rakha jayega.
- Rendering code usi immutable string ko Arabic-capable font aur RTL layout mein draw karega. Line wrapping aur visual placement text data ko badal nahin sakte.
- Renderer input aur saved source string ka code-point equality/checksum check post se pehle pass hona zaroori hai.
- Font file aur font version record hon. Font ki wajah se koi harf, harakat ya ligature ghalat nazar aaye to render reject hoga.
- Tanzil ka source credit aur `https://tanzil.net` ka link post ke attribution area ya caption mein diya jayega. Tanzil ka copyright notice project record aur munasib public source/credit page mein rakha jayega; use chupaya ya badla nahin jayega.

### 4.2 Tarjuma

- QuranEnc Urdu tarjuma pehla candidate source ho sakta hai. Doosra Urdu source tabhi qabool hoga jab uski licence aur translator rights documented aur approved hon.
- QuranEnc translation key, translator, title, version aur last-update metadata API/list se record ki jayegi; hard-code ki hui purani key ko baghair dobara tasdeeq use nahin kiya jayega.
- Tarjuma Arabic se AI ke zariye dobara nahin banega. Approved source ka Urdu matn liya jayega aur sirf rights-approved transliteration pipeline se Roman script mein dikhaya jayega.
- Source ke tarjume mein koi lafz add, delete, replace ya paraphrase nahin hoga.
- Footnote markers ko khud se nahin hataya jayega. Agar source footnotes deta ho to source terms aur readability ke mutabiq unka asal handling documented hoga.
- Tarjuma ke saath translator, publisher/source, translation version aur Surah/Ayah reference dena lazmi hai.
- QuranEnc ya approved source par nayi version aaye to cached tarjuma ko review aur update kiya jayega; purani version par chupke se post jari nahin rahegi.

### 4.3 Ayah uniqueness

- Har `surah:ayah` ya ayah range jo kabhi publish ho chuki ho, dobara istemal nahin hogi.
- Paanch-slide post mein agar ek musalsal ayah range ho to har included ayah ID history mein alag record hogi.
- Sirf wording badal kar, naya background laga kar ya doosra topic title de kar wahi ayah dobara publish nahin ki ja sakti.

## 5. Hadith policy

### 5.1 Source aur retrieval

- HadeethEnc research aur metadata ke liye primary source hoga.
- Official HadeethEnc API ya uske official downloads ka current documented interface hi istemal hoga. API version, endpoint aur response schema ko implementation ke waqt official docs se dobara verify kiya jayega.
- API response mein `id`, `hadeeth`, `grade`, `reference` aur `attribution` jaise fields mukhtalif zubanon mein mukhtalif ya optional ho sakte hain. Code har field ko optional samajh kar validate karega; missing field ko khud se nahin bharega.
- Urdu translation aur Arabic canonical record ko ek hi Hadith ID se match kiya jayega. Grading ke liye source ka canonical Arabic metadata record bhi hasil kiya jayega.

### 5.2 Sirf Sahih grading

- Sirf woh record qabool hoga jiska grading field HadeethEnc ke official metadata mein wazeh taur par Sahih ho.
- Recommended strict gate: Arabic canonical record ke `grade` field ka exact approved value `صحيح` ho. Sirf exact source value ki whitelist use hogi.
- `grade` null, missing, unknown, ambiguous, `حسن`, `ضعيف`, `موضوع`, ya kisi ghair-Sahih darje par ho to record reject hoga.
- `حسن صحيح` jaisi mixed wording ko is policy ke tehat automatic Sahih nahin maana jayega; alag documented scholarly policy ke baghair reject hoga.
- Urdu translation record ka apna grade agar maujood ho aur canonical Arabic grade se takraata ho to record reject hoga.
- AI, embedding model, search rank, popularity, narrator ki shohrat ya kisi doosri website ki rai se grading kabhi tay nahin hogi.
- Grading field mein tabdeeli aaye to purana cached approval khatam hoga aur fresh source check hoga.

### 5.3 Reference aur matn

- Hadith ke liye HadeethEnc ID, collection/source ka naam, hadith number ya source-provided reference, narrator agar maujood ho, grade aur source URL save hon.
- Slide 3 par mukammal reference dena lazmi hai. Agar source metadata se mukammal reference hasil na ho to Hadith istemal nahin hogi.
- Urdu Hadith translation ko sirf approved transliterator se Roman Urdu banaya jayega. AI paraphrase, mukhtasar karna ya jumlay chhorna mana hai.
- Hadith ke matn mein source ke ilawa koi naya jumla shamil nahin hoga. Wazahat alag slide par hogi aur use Hadith ka hissa nahin dikhaya jayega.
- Ek Hadith ID lifetime mein sirf aik martaba publish hogi.

## 6. Topic selection aur dobara istemal rokna

### 6.1 Topic catalogue

Topics ko pehle se mojood catalogue mein categories ke saath rakha jayega, misaal ke taur par: ikhlaq, amanat, sachai, sabr, shukr, walidain, huqooq-ul-ibaad, namaz, dua, ilm, insaf aur rozmarrah muamlaat. Category list editable hogi aur har category ke saath approved source-pair map ho sakta hai.

### 6.2 Cooldown aur uniqueness

- Aik topic ya uske qareebi semantic topic ko kam az kam 7 mukammal din tak dobara select nahin kiya jayega.
- Quran ayah aur Hadith ki uniqueness alag aur lifetime-level hogi; unke liye 7 din ka cooldown kaafi nahin.
- Exact duplicate title, text, ayah ID, Hadith ID ya source record ID hamesha reject hoga.
- Similarity check pichlay tamam published topics, titles, captions aur slide text ke muqablay mein hoga.
- Initial similarity policy: `0.82` ya us se zyada semantic similarity ko near-duplicate samajh kar candidate reject karo. `0.75–0.819` ko bhi same-topic cluster ke saath compare karke reject ya human review queue mein bhejo. Threshold ko test data se calibrate karo; yeh scholarly measurement nahin, editorial duplicate filter hai.
- Agar embedding/similarity service fail ho to system safe fallback ke baghair publish nahin karega.

### 6.3 Controlled random selection

- Pehle sirf eligible topic pool banao; uske baad hi random selection ho.
- Topic selection weighted random hoga: kam istemal hui categories ko zyada weight, recent categories ko kam weight.
- Random seed, eligible pool, chosen topic aur rejection reasons D1 mein store honge.
- Random selection kabhi bhi source verification, licence ya uniqueness checks ko bypass nahin karega.
- Agar eligible pool mein munasib topic na ho to us din post skip hogi. Repeat content se quota poora nahin kiya jayega.

## 7. Har post ka lazmi paanch-slide naqsha

Har Instagram carousel mein **bilkul 5 slides** hongi. Na 4, na 6. Har slide ka role mustaqil hoga.

### Slide 1 — Mauzu ka ta'aruf

- Topic ka chhota aur saaf title.
- 1–2 asaan Roman Urdu jumlay jo masla ya sabaq introduce karein.
- Koi ghair-sabit claim, sensational hook ya clickbait nahin.

### Slide 2 — Quran ki ayah

- Tanzil ka exact original Arabic matn.
- Approved Urdu tarjume ki rights-approved Roman Urdu transliteration.
- Surah aur ayah number ka wazeh hawala.
- Tarjuma ka naam/version aur source credit caption ya chhote attribution area mein.

### Slide 3 — Sahih Hadith

- HadeethEnc ke Urdu tarjume ki rights-approved Roman Urdu transliteration.
- Grade source metadata se verified Sahih.
- Mukammal collection/reference, hadith number, HadeethEnc ID/source link aur zaroori attribution.
- Reference chhupana ya sirf "Sahih Hadith" likhna kaafi nahin.

### Slide 4 — Samajh aur tasdeeq shuda rabt

- Roman Urdu mein apni mukhtasar editorial wazahat.
- Quran aur Hadith ke darmiyan rabt sirf tab bayan ho jab dono ka mushtarka pehlu ya ta'yidi relation credible source aur approved relation record se sabit ho.
- Kisi ayah ko Hadith ka sabab-e-nuzul, tafsir ya direct explanation tab tak na kaho jab tak approved scholarly reference isay wazeh na kare.
- Wazahat ko Quran/Hadith ka asal matn ya kisi scholar ka lafzi quote bana kar pesh na karo.
- AI-generated explanation ko kisi scholar, mufassir ya muhaddith ke naam se mansoob karna mana hai.

### Slide 5 — Rozmarrah zindagi mein amal

- 1–3 saada, practical aur ghair-fiqhi actions.
- Amal ko ayah/Hadith ke verified ma'ni se joro.
- Naya farz, haram, wajib ya halal/haram ruling khud se na nikalo.
- Aakhir mein narm CTA ho sakta hai, masalan: "Is sabaq ko aaj apni zindagi mein apnane ki koshish karein."

## 8. Wazahat, rabt aur ilmiyati review

- AI sirf pehle se verified source records par mabni original explanatory draft likh sakta hai.
- Slide 4 ka relation record alag table mein hoga: ayah ID, Hadith ID, relation type, supporting references, reviewer, review date aur approval status.
- Relation type ki misaal: `same_theme`, `mutual_support`, `general_principle`. `explains`, `tafsir`, `cause_of_revelation` ya `direct_context` jaise mazboot labels ke liye khaas scholarly evidence zaroori hai.
- Agar rabt seedha aur wazeh sabit nahin hota, topic reject hoga; zabardasti connection nahin banega.
- Tafsir ya sharh ke source ka licence bhi alag verify hoga. Sirf research ke liye dastiyab hone ka matlab republication ki ijazat nahin.
- Fiqhi ya aqeede ke masail ke liye qualified reviewer ki written approval lazmi hai. Is approval ka record D1 mein rahega.

## 9. Design aur rendering policy

### 9.1 Canvas

- Har slide portrait 4:5 hogi.
- Canvas: `1080 x 1350` pixels.
- Paanchon slides ka crop, margin aur visual rhythm consistent hoga.
- Instagram carousel ke liye sab slides ka aspect ratio aik jaisa rakho; test account par final crop zaroor check karo. Meta docs ke mutabiq carousel images pehli image ke mutabiq crop hoti hain aur default crop 1:1 ho sakta hai. Is liye 4:5 source JPEGs ko test account par verify karo; agar Meta unhein 1:1 mein crop kare aur 4:5 ko preserve karne ka supported tareeqa confirm na ho, post rok do.

### 9.2 Visual style

- Premium Islamic editorial look: saaf layout, narm contrast, balanced spacing, subtle geometric texture aur readable typography.
- Background image mein koi text, Quranic ayah, Hadith, Arabic/Urdu calligraphy, logo ya watermark generate nahin hoga.
- Background ke liye AI image generator sirf text-free visual asset bana sakta hai.
- Religious text, references aur titles hamesha programmatic renderer se draw honge; image model se kabhi generate nahin honge.
- Arabic font RTL aur Uthmani glyphs ko support kare. Roman Urdu font readable ho aur low-resolution preview mein bhi saaf nazar aaye.
- Har slide par readable font size, safe margins aur line length test hon. Matn fit na ho to font ko ghair-ma'mooli had tak chhota karne ke bajaye copy ko source-preserving line breaks mein layout karo; asal lafz mat kaato.

### 9.3 Render verification

- Renderer ko ek structured content manifest diya jayega. Har text block ka type, exact string, direction, font, source ID aur source hash manifest mein ho.
- Slide 2 Arabic field ka source checksum aur render manifest ka checksum match hona lazmi hai.
- Render ke baad paanch JPG files, exact dimensions, file readability aur matching slide order check hon.
- Render input mein Devanagari Unicode range `U+0900–U+097F` ka koi character nahin hona chahiye.
- English text lint sirf approved source names, collection titles, references aur technical identifiers ko allow karega. English jumla ya paragraph reject hoga.
- AI-generated background mein agar text/calligraphy/watermark nazar aaye to image dobara banegi ya reject hogi.
- Aakhri preview ko human spot-check ke liye dikhana recommended hai; magar koi human approval source/licence gate ka badal nahin.

## 10. Caption, hashtags aur alt text

- Caption Roman Urdu mein hogi, aur carousel ki daleelon se bahar koi naya deeni claim nahin karegi.
- Source names aur references asal Latin spelling mein ho sakte hain.
- Hashtags Roman Urdu ya aam relevant tags ho sakte hain; English paragraph ya misleading trending tags nahin.
- Alt text Roman Urdu mein slide ka mukhtasar aur haqeeqi bayan hoga. Arabic ayah ke liye alt text uski jagah naya tarjuma nahin banega.
- Caption mein source credits, translation version aur Hadith reference ki zaroorat puri ki jayegi.
- Koi sponsored placement ya inappropriate ad Quran/Hadith content ke saath nahin lagaya jayega.

## 11. Automation architecture

### 11.1 Cloudflare Workers AI

- Model ka kaam topic ideas, Roman Urdu explanatory drafts, caption drafts aur similarity support tak mehdood hai.
- Model ko raw source text ko rewrite karne, Hadith grade karne, reference banane, ya licence interpret karne ka ikhtiyar nahin.
- Worker AI binding se model call karega; exact model ID deployment config mein pin hogi aur change audit log mein aayega.
- Structured output ko schema validation se guzarna hoga. Malformed output par retry ke baad fail closed.
- Workers AI ki free allocation unlimited nahin: current documentation ke mutabiq Free Workers plan par 10,000 Neurons per din ki free allocation hai; limit cross hone par requests fail ho sakti hain. Model ke mutabiq paid billing ki shart bhi ho sakti hai.

### 11.2 Cloudflare D1

D1 ko source-of-truth operational database banaya jayega. Kam az kam yeh logical tables hon:

- `source_registry`: source, licence, translator, version, rights status aur review dates.
- `quran_ayahs`: surah, ayah, exact Arabic text, source version, checksum.
- `quran_translations`: translation key, Urdu source text, Roman transliteration, version, rights approval.
- `hadith_records`: HadeethEnc ID, Urdu source text, Roman transliteration, Arabic grade metadata, reference, version.
- `topic_catalogue`: topic ID, category, keywords aur approved source pair.
- `topic_history`: selected/published topic, timestamp, cooldown state.
- `published_ayahs` aur `published_hadiths`: lifetime uniqueness registry.
- `relation_registry`: ayah-Hadith relation, evidence, reviewer aur approval.
- `content_runs`: prompts/version IDs, candidates, rejection reasons aur status.
- `render_assets`: five image URLs, dimensions, hashes aur manifest.
- `publishing_log`: Meta container IDs, response status, published media ID aur timestamp.

D1 migrations ko version control mein rakha jayega. Queries parameterized/prepared statements se chalengi. Source text ko mutable content table mein overwrite na karo; nayi version ko naya versioned record banao. Free plan ke storage, query aur database limits ko current D1 limits page se verify karo; D1 ko unlimited free storage na samjho.

### 11.3 GitHub Actions

- Schedule aur CI workflow GitHub Actions mein hoga.
- Schedule mein `Asia/Kolkata` IANA timezone use ki ja sakti hai; schedule default branch ke latest commit par run hota hai. Workflow ko `workflow_dispatch` se manual run bhi diya ja sakta hai.
- Har run ka unique `run_id`, schedule time, git commit aur configuration version log hoga.
- GitHub Actions, Cloudflare Worker ko authenticated request bhejega. API secret GitHub Secrets mein hoga.
- Public repository mein inactivity ki wajah se scheduled workflow disable ho sakta hai; monitoring/heartbeat aur manual recovery process rakho.
- Retry idempotent hon: ek hi run dobara chalne par duplicate publish na ho.

### 11.4 GitHub Pages

- GitHub Pages ko static site hosting ke taur par use karo: public preview gallery, source-credit page, policy/version page aur Meta ko dene ke liye public slide JPEG assets.
- GitHub Pages backend, database ya secret store nahin hai. Meta token, Cloudflare secret, private approval notes ya user data kabhi Pages par mat rakho.
- Meta publishing ke waqt slide image URLs publicly reachable honi chahiye. Pages par sirf woh assets rakho jinhein public access dena manzoor ho.
- Unpublished carousel asset ko public Pages path par rakhne se woh technically public ho sakta hai; is risk ko qabool na ho to alternate authorized public media host use karo.

### 11.5 Official Meta Instagram API

- Sirf eligible Instagram Professional account ke liye official login, permissions aur access token setup karo.
- Meta ke current docs ke mutabiq publishing ke liye suitable login flow, relevant content-publishing permission, public media URL aur zaroorat par Page Publishing Authorization chahiye.
- Carousel ke liye har image ka child media container banao; phir `media_type=CAROUSEL` parent container ko child IDs ke saath banao; container ready ho to `media_publish` se publish karo.
- Carousel mein DeenFlow AI hamesha 5 images bhejega, halanke Meta ki current documentation mein zyada se zyada 20 carousel items ki limit di gayi hai.
- Har image child container ke liye `image_url` aur `is_carousel_item=true` bhejo. Meta ke current docs ke mutabiq Instagram publishing ke liye JPEG image format supported hai; PNG ko seedha publish asset na banao.
- Publishing se pehle container status check karo. `ERROR`, `EXPIRED` ya unresolved `IN_PROGRESS` par publish complete samajh kar success report nahin karna.
- API version ko implementation ke waqt Meta docs se verify karo; code mein obsolete version hard-code na rakho.
- Tokens server-side Worker secret storage mein hon. Browser, Pages, public repository, image metadata ya logs mein token na aaye.
- Publishing quota aur permissions runtime par verify hon; permission error par manual review/reauthorization queue banao.

## 12. End-to-end automated pipeline

1. **Trigger:** GitHub Actions schedule ya manual dispatch se run shuru.
2. **Preflight:** secrets, API reachability, model allowance, D1 aur Meta token check.
3. **Rights preflight:** QuranEnc aur HadeethEnc transliteration permissions current aur approved hain ya nahin.
4. **Candidate pool:** D1 se eligible topics, source records aur recent history hasil.
5. **Topic selection:** controlled random selection; 7-day cooldown aur similarity gate.
6. **Source retrieval:** Tanzil, QuranEnc aur HadeethEnc ke exact records fetch; raw data + checksum save.
7. **Quran gate:** ayah ID uniqueness, Arabic checksum, translation version aur licence check.
8. **Hadith gate:** same ID par Arabic grade metadata aur Urdu translation match; exact Sahih whitelist, full reference aur unique ID check.
9. **Transliteration:** approved deterministic Urdu-to-Roman converter; no AI rewriting.
10. **Editorial draft:** Workers AI se slide 1, 4, 5 aur caption ke Roman Urdu drafts; slide 2/3 ke source texts untouched.
11. **Meaning/relation gate:** verified relation registry aur relevant scholarly source check; prohibited ruling detection.
12. **Language gate:** Roman Urdu lint, Devanagari rejection, English paragraph rejection.
13. **Render:** exactly five 1080x1350 JPGs; all religious text programmatically rendered.
14. **Visual gate:** file count, dimensions, hashes, Arabic equality aur image text-background policy check.
15. **Publish gate:** all checks green; public URLs accessible; Meta permissions/quota/container status okay.
16. **Publish:** 5-child carousel through official Meta flow.
17. **Audit:** source versions, licenses, hashes, exact text IDs, prompts, reviewer approvals, API response and published post ID D1 mein save.
18. **Post-run:** alerts bhejo; fail hone par post skip karo, source text ya history ko mutate mat karo.

## 13. Verification checklist

### Deeni aur source checks

- [ ] Quran Arabic Tanzil se li gayi hai.
- [ ] Arabic source string aur renderer string code-point level par bilkul same hain.
- [ ] Surah/Ayah reference source metadata se match karta hai.
- [ ] Tarjuma ka translator, publisher, translation version aur licence record hai.
- [ ] Roman-script rendering ki explicit written permission record mein hai.
- [ ] Hadith HadeethEnc se isi ID par Urdu aur Arabic canonical metadata ke saath match hai.
- [ ] Grade field exact approved Sahih value par hai; model ne grading nahin ki.
- [ ] Mukammal reference, source ID aur version mojood hain.
- [ ] Hadith Roman transliteration rights approved hain.
- [ ] Ayah aur Hadith dono pehle kabhi publish nahin hue.
- [ ] Ayah-Hadith relation approved evidence ke saath register mein hai.

### Zubaan aur design checks

- [ ] Total slides bilkul 5 hain.
- [ ] Har slide 1080 x 1350 aur 4:5 hai.
- [ ] Arabic RTL render theek hai aur koi harf cut nahin.
- [ ] Roman Urdu simple aur consistent hai.
- [ ] Devanagari character count zero hai.
- [ ] English prose/paragraph count zero hai; sirf permitted names/references bache hain.
- [ ] Backgrounds mein text, calligraphy ya watermark nahin.
- [ ] Religious text programmatically render hua hai.
- [ ] Caption aur alt text Roman Urdu mein hain.

### Topic aur publishing checks

- [ ] Topic ka 7-day cooldown complete hai.
- [ ] Similarity check previous posts ke against pass hai.
- [ ] Source rights review current hai.
- [ ] Meta account, permissions, token aur publishing quota valid hain.
- [ ] Paanchon public media URLs Meta fetch kar sakta hai.
- [ ] Carousel container ready status mein hai.
- [ ] Publish response aur media ID save hue hain.

## 14. Publishing rejection conditions

In mein se koi aik condition bhi ho to post **REJECT** ya **HOLD** hogi:

1. Quran Arabic source, checksum ya ayah reference mismatch.
2. Arabic string mein aik bhi character ki tabdeeli.
3. Tarjuma ka translator, edition, version ya source missing.
4. Roman transliteration rights ka written proof missing, expired ya scope se bahar.
5. Hadith ID, Urdu translation aur Arabic canonical record ka mismatch.
6. Grade missing, ambiguous, non-Sahih, ya exact approved whitelist se bahar.
7. AI ne Hadith grade, source reference ya religious quote banaya.
8. Mukammal Hadith reference ya source attribution missing.
9. Ayah ya Hadith ID pehle publish ho chuki.
10. Topic cooldown 7 din se kam.
11. Similarity score duplicate threshold par ya us se upar.
12. Slide count paanch se mukhtalif.
13. Devanagari text, English paragraph ya ghair-approved language.
14. Quran/Hadith text AI image ke andar generate hua, manually retyped hua ya source ke baghair aaya.
15. Slide 4 ka Quran-Hadith relation unverified ya overclaimed.
16. Slide 5 mein ghair-sabit fiqhi ruling ya naya farz/haram claim.
17. Background mein readable text, religious calligraphy, watermark ya misleading imagery.
18. Rendering, RTL, font, dimensions, crop ya legibility test fail.
19. Meta permissions, token, public media URL ya quota check fail.
20. Meta response unresolved ho; system post ko published declare na kare.
21. Kisi source ki nayi version ya licence update ke baad rights/currentness verify na ho.
22. Model, transliterator ya source endpoint ka version unrecorded ho.

## 15. Source licensing checklist

Har source ke liye alag rights review banao; ek source ki permission doosre source par apply nahin hoti.

### 15.1 Tanzil

- [ ] Source: Tanzil Project.
- [ ] Edition/version aur retrieval date record.
- [ ] CC BY 3.0 notice aur Tanzil ke additional terms ka record.
- [ ] Verbatim copying only; Arabic string mein koi change nahin.
- [ ] Tanzil attribution aur `https://tanzil.net` link dikhaya gaya.
- [ ] Required copyright notice preserve kiya gaya.
- [ ] Updates/errata monitor karne ka process maujood.

### 15.2 QuranEnc ya alternate Urdu Quran translation

- [ ] Source publisher aur original translator identify.
- [ ] Exact Urdu translation version aur last-update date record.
- [ ] Publisher aur underlying translator/rightsholder se rights scope confirm.
- [ ] Written permission explicitly Urdu-to-Roman-script transliteration ko allow karti hai.
- [ ] Permission Instagram/social media redistribution ko cover karti hai.
- [ ] Commercial use/monetization ka status clear hai; agar clear nahin to monetized use band.
- [ ] Required attribution, source link, version aur transcript information preserve.
- [ ] No-addition/no-deletion/no-modification shart transliteration ke saath compatible hone ki written confirmation.
- [ ] Version update aur notification process set.

### 15.3 HadeethEnc

- [ ] Source: HadeethEnc / relevant publisher.
- [ ] Hadith ID, Urdu translation version aur Arabic grade metadata record.
- [ ] Written permission Urdu-to-Roman transliteration ko explicitly cover karti hai.
- [ ] Instagram/social media use aur commercial status clear hain.
- [ ] HadeethEnc source, version, attribution aur full reference preserve.
- [ ] No-addition/no-deletion/no-modification shart transliteration ke saath compatible hone ki written confirmation.
- [ ] Latest version check aur correction notification process set.

### 15.4 Visual assets, fonts aur software

- [ ] AI background-generation tool ke commercial/use rights review.
- [ ] Font ki embedding, web use, image rendering aur commercial rights review.
- [ ] Icons, patterns, photos aur stock assets ka licence record.
- [ ] Generated image mein third-party logo, watermark, protected calligraphy ya copied artwork nahin.
- [ ] GitHub Actions, Pages, Cloudflare, Meta aur other vendor terms/configuration ki review date record.

## 16. Audit aur governance

- Har post ke saath immutable audit bundle save hoga: content manifest, raw source metadata, checksums, license IDs, translation versions, grade value, similarity results, prompt/model versions, transliterator version, render hashes, Meta response.
- `published` status sirf Meta se successful published media ID milne ke baad set hoga.
- Failed run ke liye rejection reason code save hoga; source ya history ko delete karke dobara try karna mana hai.
- Emergency takedown ke liye published post ID aur source records se reverse lookup mumkin hona chahiye.
- Source terms badalne, API schema change hone ya license revoke hone par related source `suspended` ho aur future publishing ruk jaye.
- Manual override sirf operational issue ke liye ho sakta hai; authenticity, exact Arabic, rights aur lifetime uniqueness gates override nahin ho sakte.

## 17. Launch gate

DeenFlow AI ko production publishing ke liye tab tak enable na karo jab tak:

1. QuranEnc (ya selected alternate) ki Roman-script transliteration permission likhit taur par confirm na ho.
2. HadeethEnc ki Urdu-to-Roman transliteration permission likhit taur par confirm na ho.
3. Approved transliterator aur human-reviewed mapping profile test na ho.
4. Sahih grade whitelist aur Arabic/Urdu ID matching test pass na ho.
5. Relation registry aur editorial review path taiyar na ho.
6. D1 uniqueness constraints, backups aur audit logging test na hon.
7. Meta Professional account, app review/access, permissions aur test carousel publish successfully validate na ho.

**Default launch state: `SAFE_MODE / PUBLISHING_DISABLED`.** Rights ya source mein shak ho to post nahin hogi. DeenFlow AI ka maqsad roz post karna nahin, balkeh sirf durust aur jaiz taur par reusable content post karna hai.

---

## 18. Official references

1. Tanzil Text License: https://tanzil.net/docs/Text_License
2. Tanzil Download and Terms: https://tanzil.net/pub/download/
3. QuranEnc Terms of Use: https://quranenc.com/ur/home/about/terms-of-use
4. QuranEnc API documentation: https://quranenc.com/en/home/api/
5. HadeethEnc home and Terms and Policies: https://hadeethenc.com/en
6. HadeethEnc API reference published by the IslamHouse-API hub: https://documenter.getpostman.com/view/5211979/TVev3j7q
7. IslamHouse-API developer hub and source-content policy: https://islamhouse-api.github.io/multilingual-quran-hadith-islamic-content-database-api-hub/
8. Cloudflare Workers AI bindings: https://developers.cloudflare.com/workers-ai/configuration/bindings/
9. Cloudflare Workers AI pricing: https://developers.cloudflare.com/workers-ai/platform/pricing/
10. Cloudflare D1 Worker API: https://developers.cloudflare.com/d1/worker-api/
11. Cloudflare D1 limits: https://developers.cloudflare.com/d1/platform/limits/
12. GitHub Actions workflow syntax and schedule: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
13. GitHub Pages overview: https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages
14. Meta Instagram Content Publishing: https://developers.facebook.com/documentation/instagram-platform/content-publishing

**Policy note:** Vendor documentation aur source terms waqt ke saath badal sakte hain. Production deployment ke din har link, API schema, account eligibility aur licence ko dobara verify karna lazmi hai.

## 19. Implementation baseline v1.1 (3 December 2026)

Yeh section purani conflicting policy par tarjeeh rakhta hai. Sirf software policy tayyar hai; production launch ki ijazat nahin.

- `SAFE_MODE`, `DRY_RUN` aur `publishing.enabled=false` default hain. `SUPERVISED` sirf approved rights aur technical gates ke baad; `AUTO` sirf kam az kam 14 successful supervised daily posts, Roman Urdu human review aur tamam launch gates ke baad. User approval lazmi hai.
- Writer GPT-OSS-20B (`@cf/openai/gpt-oss-20b`), critic Llama 4 Scout (`@cf/meta/llama-4-scout-17b-16e-instruct`), background FLUX.1 Schnell (`@cf/black-forest-labs/flux-1-schnell`). Model availability, response schemas aur free-tier access deployment par verify hon. AI transliteration mana hai; deterministic, human-reviewed mapping profile lazmi hai. Ambiguity par HOLD.
- GitHub Actions generation 18:47 IST (13:17 UTC; `17 13 * * *`), Cloudflare Cron publishing 08:00 IST (02:30 UTC; `30 2 * * *`). Generation next IST date ke liye reservation banaye. Schedulers exact-time guarantee nahin dete. GitHub Actions REST se AI call kar sakta hai; Worker mein binding sirf zaroorat par. D1 access authenticated Worker ke zariye.
- Instagram Login flow preferred per existing Google Doc: `instagram_business_basic`, `instagram_business_content_publish`; confirm app scope, version, token expiry and actual account at deployment. No blind retry after uncertain publish: `PUBLISH_UNCERTAIN` lock, manual reconciliation, alert. Only confirmed media ID marks PUBLISHED.
- Shared free allocation 10,000 Neurons/day; remain Workers Free, stop on unknown/exhausted budget; one background with at most two retries subject to remaining budget. No automatic paid fallback. Protect API secrets in GitHub/Worker secret stores, never Docs, prompts, public manifests or logs. Rotate any credential exposed in a shared document.
- Preserve 50 curated topic seeds, 7-day topic cooldown, 14-day concept cooldown, lifetime published Ayah and Hadith uniqueness (also normalize verified classical reference aliases; ambiguous aliases HOLD), all-history semantic review and validated thresholds. Reserve date and references atomically; release only on confirmed nonpublication. Uncertain outcome retains lock.
- Five JPEGs 1080 x 1350, 4:5; five distinct readable layouts, swipe cue on slides 1–4, closing takeaway on slide 5. No depiction of Prophets/Angels or fabricated religious scenes; text-free AI backgrounds. No consecutive repeated background. Preserve original source text exactly; verify shaping/render manifest plus visual checks, not image hash alone.
- `source_policy.md` is mandatory for rights and evidence. No public hosting of unapproved material, private approvals or synthetic religious-looking fixtures. No nasheed or affiliate functionality assumed by this five-image baseline; monetization disabled until rights and platform terms are reviewed.
- Phase 1.2/1.3 produce policy files only; Step 1.4 remains pending until source rights evidence exists. All deployment and API tests remain for subsequent phases. No fabricated test results.
