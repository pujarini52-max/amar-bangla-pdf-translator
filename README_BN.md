# আমার বাংলা PDF Translator

এই প্রকল্পটি একটি ব্যক্তিগত Streamlit ওয়েব অ্যাপের MVP।

## কী করে
- Hindi / English PDF থেকে লেখা বের করে
- টেক্সট PDF-এ সরাসরি extraction করে
- স্ক্যান করা পৃষ্ঠায় Tesseract OCR চালায়
- প্রতিটি মূল পৃষ্ঠা আলাদা করে অনুবাদ করে
- পৃষ্ঠা-ক্রম বজায় রেখে বাংলা PDF তৈরি করে

## গুরুত্বপূর্ণ সীমাবদ্ধতা
- এটি মূল বইয়ের হুবহু ডিজাইন/লাইন-ব্রেক/ছবি/টেবিল পুনর্নির্মাণ করে না। প্রতিটি মূল পৃষ্ঠার লেখা ধারাবাহিকভাবে অনুবাদ করে নতুন ডকুমেন্টে সাজায়।
- OCR ভুল করতে পারে; তাই তৈরি PDF মূল বইয়ের সঙ্গে মিলিয়ে দেখা জরুরি।
- API/মডেল অনুবাদে ভুল বা বাদ পড়া ঘটাতে পারে। এই MVP প্রতিটি পৃষ্ঠা প্রসেস করে, কিন্তু শতভাগ নির্ভুলতা বা শূন্য বাদ পড়ার নিশ্চয়তা দিতে পারে না।
- বড় বইয়ের জন্য API quota, server memory ও processing time-এর সীমা থাকতে পারে।
- PDF-এ থাকা ছবি/চার্টের ভেতরের লেখা OCR নির্ভর; জটিল টেবিলের বিন্যাস একই থাকবে না।

## চালানোর নিয়ম
Python 3.10+ এবং Tesseract OCR, LibreOffice ও Bengali font ইনস্টল থাকতে হবে।

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Gemini API key
Google AI Studio থেকে API key নাও:
https://aistudio.google.com/app/apikey

অ্যাপ চালু হলে key পেস্ট করো। Key এই অ্যাপের কোডে হার্ডকোড করা নেই।

## Streamlit Community Cloud-এ প্রকাশ
1. এই ZIP-এর ফাইলগুলো GitHub repository-তে আপলোড করো।
2. Streamlit Community Cloud-এ GitHub repository connect করো।
3. Main file path হিসেবে `app.py` দাও।
4. `packages.txt`-এর system packages install হবে; তারপর deploy করো।
5. Deploy হলে একটি public web URL পাওয়া যাবে।

এটি এখনো public URL-এ deploy করা হয়নি।
