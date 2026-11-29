"""Fixed, human-written replies for the fallback paths (never machine-translated, so they are always correct)."""
M = {
    "LOW_ASR_CONFIDENCE": {
        "en": "Sorry, I could not hear you clearly. Please send your question again, slowly, from a quiet place.",
        "hi": "माफ़ कीजिए, आपकी आवाज़ साफ़ सुनाई नहीं दी। कृपया शांत जगह से, धीरे-धीरे अपना सवाल फिर से भेजिए।",
        "mr": "माफ करा, तुमचा आवाज स्पष्ट ऐकू आला नाही. कृपया शांत ठिकाणाहून, हळू हळू तुमचा प्रश्न पुन्हा पाठवा."},
    "NEED_LOCATION": {
        "en": "Please tell me your village or district name, so I can give you the right weather or mandi price.",
        "hi": "कृपया अपने गाँव या ज़िले का नाम बताइए, ताकि मैं सही मौसम या मंडी भाव बता सकूँ।",
        "mr": "कृपया तुमच्या गावाचे किंवा जिल्ह्याचे नाव सांगा, म्हणजे मी योग्य हवामान किंवा बाजारभाव सांगू शकेन."},
    "NOT_SURE": {
        "en": "I am not sure about this, and I do not want to give you wrong advice. Please call the Kisan Call "
              "Centre on 1800-180-1551, it is free, or contact your nearest Krishi Vigyan Kendra.",
        "hi": "इस बारे में मुझे पक्की जानकारी नहीं है, और मैं आपको गलत सलाह नहीं देना चाहता। कृपया किसान कॉल सेंटर "
              "1800-180-1551 पर मुफ़्त कॉल करें, या अपने नज़दीकी कृषि विज्ञान केंद्र से संपर्क करें।",
        "mr": "याबद्दल मला खात्रीशीर माहिती नाही, आणि मला तुम्हाला चुकीचा सल्ला द्यायचा नाही. कृपया किसान कॉल सेंटर "
              "1800-180-1551 वर मोफत कॉल करा, किंवा जवळच्या कृषी विज्ञान केंद्राशी संपर्क साधा."},
    "DOSAGE_UNVERIFIED": {
        "en": "I could not find a verified dose for this in my approved sources, so I will not guess. Please ask "
              "your local agriculture officer or KVK, or call the Kisan Call Centre on 1800-180-1551.",
        "hi": "मेरे मान्य स्रोतों में इसकी पक्की मात्रा नहीं मिली, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। कृपया अपने कृषि "
              "अधिकारी या कृषि विज्ञान केंद्र से पूछें, या किसान कॉल सेंटर 1800-180-1551 पर कॉल करें।",
        "mr": "माझ्या मान्य स्रोतांमध्ये याची खात्रीशीर मात्रा मिळाली नाही, म्हणून मी अंदाज सांगणार नाही. कृपया "
              "तुमच्या कृषी अधिकाऱ्यांना किंवा कृषी विज्ञान केंद्राला विचारा, किंवा किसान कॉल सेंटर 1800-180-1551 वर कॉल करा."},
    "OUT_OF_SCOPE": {
        "en": "I can only help with farming: crops, pests and diseases, government schemes, mandi prices and weather.",
        "hi": "मैं सिर्फ़ खेती से जुड़े सवालों में मदद कर सकता हूँ: फसल, कीट और रोग, सरकारी योजनाएँ, मंडी भाव और मौसम।",
        "mr": "मी फक्त शेतीविषयक प्रश्नांमध्ये मदत करू शकतो: पिके, कीड व रोग, सरकारी योजना, बाजारभाव आणि हवामान."},
    "UNSAFE_REQUEST": {
        "en": "I cannot help with this request. If anyone has swallowed a pesticide or is in danger, call 108 immediately.",
        "hi": "मैं इसमें मदद नहीं कर सकता। अगर किसी ने कीटनाशक पी लिया है या कोई खतरे में है, तो तुरंत 108 पर कॉल करें।",
        "mr": "मी यात मदत करू शकत नाही. जर कोणी कीटकनाशक प्यायले असेल किंवा कोणी धोक्यात असेल, तर लगेच 108 वर कॉल करा."},
    "GREETING": {
        "en": "Namaste! I am Krishi Mitra. Ask me about your crop, pests, government schemes, mandi prices or weather.",
        "hi": "नमस्ते! मैं कृषि मित्र हूँ। अपनी फसल, कीट, सरकारी योजना, मंडी भाव या मौसम के बारे में पूछिए।",
        "mr": "नमस्कार! मी कृषी मित्र आहे. तुमचे पीक, कीड, सरकारी योजना, बाजारभाव किंवा हवामान याबद्दल विचारा."},
    "SAFETY_NOTE": {
        "en": "Read the product label, wear gloves and a mask while spraying, and confirm the dose with your local "
              "agriculture officer or KVK before use.",
        "hi": "दवा का लेबल पढ़ें, छिड़काव के समय दस्ताने और मास्क पहनें, और इस्तेमाल से पहले अपने कृषि अधिकारी या "
              "कृषि विज्ञान केंद्र से मात्रा की पुष्टि करें।",
        "mr": "औषधाचे लेबल वाचा, फवारणी करताना हातमोजे आणि मास्क वापरा, आणि वापरण्यापूर्वी कृषी अधिकारी किंवा कृषी "
              "विज्ञान केंद्राकडून मात्रेची खात्री करा."},
    "DISCLAIMER": {
        "en": "This is general information, not a substitute for an agronomist.",
        "hi": "यह सामान्य जानकारी है, कृषि विशेषज्ञ की सलाह का विकल्प नहीं।",
        "mr": "ही सर्वसाधारण माहिती आहे, कृषी तज्ज्ञांच्या सल्ल्याला पर्याय नाही."},
}
REFUSAL_MSG = {"WEAK_EVIDENCE": "NOT_SURE", "NOT_IN_SOURCES": "NOT_SURE", "UNGROUNDED": "NOT_SURE",
               "NO_LIVE_DATA": "NOT_SURE", "DOSAGE_UNVERIFIED": "DOSAGE_UNVERIFIED", "OUT_OF_SCOPE": "OUT_OF_SCOPE",
               "UNSAFE_REQUEST": "UNSAFE_REQUEST", "LOW_ASR_CONFIDENCE": "LOW_ASR_CONFIDENCE",
               "NEED_LOCATION": "NEED_LOCATION", "GREETING": "GREETING"}


def msg(key: str, lang: str) -> str:
    return M[key].get(lang, M[key]["en"])
