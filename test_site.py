"""Static website smoke tester, no third-party dependencies required.

Run: python test_site.py
This checks source integrity, not browser rendering or Google's PageSpeed score.
"""
from pathlib import Path
from html.parser import HTMLParser
import re
import sys
from video_gallery import load_videos, render_videos, START, END

ROOT = Path(__file__).resolve().parent
HTML = (ROOT / 'index.html').read_text(encoding='utf-8')
CSS = (ROOT / 'styles.css').read_text(encoding='utf-8')
JS = (ROOT / 'script.js').read_text(encoding='utf-8')
VIDEOS = load_videos(ROOT)

class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.refs = []
        self.alt_missing = []
        self.img_without_dimensions = []
        self.h1 = 0
        self.links = []
        self.external_links = []
        self.videos = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'): self.ids.append(a['id'])
        if tag == 'h1': self.h1 += 1
        if tag == 'img':
            if not a.get('alt'): self.alt_missing.append(a.get('src'))
            if not a.get('width') or not a.get('height'): self.img_without_dimensions.append(a.get('src'))
        if tag == 'a':
            self.links.append(a.get('href',''))
            if a.get('target') == '_blank': self.external_links.append(a)
        if tag == 'video': self.videos.append(a)
        for key in ('src','srcset','data-poster','poster','href'):
            v = a.get(key,'')
            if v.startswith('assets/'):
                self.refs.extend(part.strip().split()[0] for part in v.split(',')) if key == 'srcset' else self.refs.append(v)

p = SiteParser(); p.feed(HTML)
tests = []
def check(name, cond, detail=''):
    tests.append((name,bool(cond),detail))

check('Exactly one main H1', p.h1==1)
check('IDs are unique', len(p.ids)==len(set(p.ids)))
check('Local anchor links resolve',all(link[1:] in p.ids for link in p.links if link.startswith('#') and len(link)>1))
check('All linked local assets exist', all((ROOT / ref).is_file() for ref in p.refs), ', '.join(ref for ref in p.refs if not (ROOT / ref).is_file()))
check('All images have descriptions', not p.alt_missing, repr(p.alt_missing))
check('All images reserve layout dimensions', not p.img_without_dimensions,repr(p.img_without_dimensions))
check('Videos avoid preloading', all(v.get('preload')=='none' for v in p.videos))
check('Video posters are deferred',len(p.videos)==len(VIDEOS) and all(not v.get('poster') for v in p.videos))
check('Video cards match editable settings', START in HTML and END in HTML and HTML.split(START,1)[1].split(END,1)[0].strip()==render_videos(VIDEOS))
check('No external CSS/JS blockers', 'fonts.googleapis.com' not in HTML and not re.search(r'<script[^>]+src=["\']https?://',HTML))
check('Responsive training hero has matching preload candidates', all(x in HTML for x in ('class="hero-portrait" src="assets/jo-hero-kettlebell-desktop.webp"','srcset="assets/jo-hero-kettlebell-mobile.webp"','rel="preload" href="assets/jo-hero-kettlebell-desktop.webp"','rel="preload" href="assets/jo-hero-kettlebell-mobile.webp"')))
check('Jo Fit Coach brand is present on both pages', all('Jo Fit Coach' in page and 'JO FIT <span>COACH' in page and 'Get Fit with JO' not in page for page in (HTML, (ROOT/'about.html').read_text(encoding='utf-8'))))
check('Responsive breakpoints present', all(f'@media(max-width:{x}px)' in CSS for x in (1120,900,700,510,350)))
check('Responsive site meta', '<meta name="viewport" content="width=device-width, initial-scale=1">' in HTML)
check('Mobile menu is accessible', 'aria-expanded="false"' in HTML and 'aria-controls="site-nav"' in HTML and 'Escape' in JS)
check('External links use safe rel', all('noopener' in a.get('rel','') for a in p.external_links))
check('Canonical and share preview configured', 'rel="canonical"' in HTML and 'property="og:image"' in HTML)
check('Site can index', 'User-agent' in (ROOT/'robots.txt').read_text() and '<urlset' in (ROOT/'sitemap.xml').read_text())
check('Core brand palette preserved', all(x in CSS for x in ['#12213B','#0A1526','#FF6A3D','#17A398','#F5F6F2']))
check('All non-archival image files are under 70 KB', all(x.stat().st_size<70000 for x in (ROOT/'assets').glob('*-fast.webp')))

# Full content restoration guard: preserve the original coaching offer in future redesigns.
ABOUT = (ROOT/'about.html').read_text(encoding='utf-8') if (ROOT/'about.html').exists() else ''
services = ['Private Personal Training','Online Personal Training','Sport Nutrition Coaching','Chronic Disease Support','Adaptive Exercise',"Children's Sport &amp; Fitness",'Corporate &amp; Community Wellness']
check('Dedicated About page exists',bool(ABOUT) and 'My passion for sport' in ABOUT)
check('Original sport science claim restored', 'Training built on 14 years of sport science, not guesswork.' in HTML)
check('Experience and sports qualifications retained', all(x in HTML for x in ['BSc Sport Science','14 years','4 years']))
check('All seven services appear', all(x in HTML for x in services), ', '.join(x for x in services if x not in HTML))
check('Audience section restored', 'id="audiences"' in HTML and HTML.count('class="audience-tile"') == 6)
check('Duplicate package cards removed', 'class="package-option"' not in HTML and 'id="packages"' not in HTML)
check('Duplicate process section removed', 'id="process"' not in HTML and 'id="consultation"' in HTML)
check('Proof-of-work and social sections exist', 'id="results"' in HTML and 'id="social"' in HTML)
check('No invented social profile URLs', all(x not in HTML for x in ['href="https://instagram.com"','href="https://tiktok.com"','href="https://facebook.com"']))
check('Father football history restored', 'Ethiopian Premier League in the 1980s' in ABOUT)
check('About page added to sitemap', 'about.html' in (ROOT/'sitemap.xml').read_text(encoding='utf-8'))
p2 = SiteParser(); p2.feed(ABOUT)
check('Dedicated About has exactly one H1 and unique IDs',p2.h1==1 and len(p2.ids)==len(set(p2.ids)))
check('Dedicated About anchor targets work',all(v[1:] in p2.ids for v in p2.links if v.startswith('#') and len(v)>1))
check('About page images exist and have dimensions', not p2.alt_missing and not p2.img_without_dimensions and all((ROOT / v).is_file() for v in p2.refs))
check('Both pages have identical inline CSS', '<style id="site-css">' in HTML and '<style id="site-css">' in ABOUT and CSS.strip() in HTML and CSS.strip() in ABOUT)
check('All four colors preserved across pages', all(code in CSS for code in ['#12213B','#FF6A3D','#17A398','#F5F6F2']))

# Dual-channel contact form: validate the actual published structure and safe client flows.
form_options=['Private Personal Training','Online Personal Training','Sport Nutrition Coaching','Chronic Disease Support','Adaptive Exercise',"Children's Sport &amp; Fitness",'Corporate &amp; Community Wellness']
check('Consultation section exists and is linked', 'id="consultation"' in HTML and 'id="enquiry"' in HTML and 'id="coach-enquiry-form"' in HTML and 'href="index.html#consultation"' in ABOUT)
check('Email form has real FormSubmit endpoint', 'action="https://formsubmit.co/josi1983ab@gmail.com"' in HTML and 'target="_blank" method="POST"' in HTML)
check('WhatsApp enquiry uses actual contact', 'id="enquiry-whatsapp-button"' in HTML and 'https://wa.me/251986890425' in HTML)
check('All seven coaching services in form', all(x in HTML[HTML.find('id="coach-enquiry-form"'):] for x in form_options))
check('Form includes required identity, goal and consent', all(x in HTML for x in ['name="name"','name="phone"','name="email"','name="service"','name="message"','id="enquiry-consent"','required']))
check('Spam honeypot, privacy and accessibility included', all(x in HTML for x in ['name="_honey"','role="status"','aria-live="polite"','https://formsubmit.co/privacy.pdf']))
check('Email send uses native FormSubmit POST without blocked AJAX', all(x in JS for x in ["coachingForm.addEventListener('submit'",'validateEnquiry(true)', 'event.preventDefault()', 'secure email submission page']) and 'data-email-endpoint=' not in HTML)
check('WhatsApp prefilled message requires user click and validation', all(x in JS for x in ["whatsappButton.addEventListener('click'",'encodeURIComponent(message)','validateEnquiry(false)','reportValidity()']))
check('Email submit checks phone or email for reply', 'validateEnquiry(true)' in JS and 'fields.email.value.trim()' in JS and 'fields.phone.value.trim()' in JS)
check('Provider confirmation before email delivery is documented', 'must confirm the receiving email address' in JS and ('one-time inbox confirmation' in HTML or 'initial mailbox confirmation' in HTML))


# Core requirements after the booking and page-structure redesign.
check('Navigation uses Services and Book Consultation, not Contact', '>Services</a>' in HTML and '>Coaching</a>' not in HTML and 'href="#consultation">Book Consultation' in HTML and 'href="#contact">Contact' not in HTML)
check('Video and photo galleries consolidated', 'class="jo-gallery-videos"' in HTML and 'id="gallery"' in HTML and 'id="training"' in HTML and HTML.count('<video ')==len(VIDEOS))
check('One client progress section, without generic journey repetitions', 'id="results"' in HTML and '<section class="section jo-transformations-section"' not in HTML and 'id="process"' not in HTML)
check('All visible images are local', not re.search(r'<img[^>]+src=["\\\']https?://', HTML, re.I))
check('Gallery photo slots remain', all('data-image-slot="gallery-0'+str(i)+'"' in HTML for i in range(1,5)))
check('FAQ remains accessible', 'class="jo-faq-items"' in HTML and HTML.count('<details>')==6 and HTML.count('<summary>')==6)
check('Consultation request includes date, time and dual channels', all(s in HTML for s in ('id="enquiry-date"','id="enquiry-time"','name="preferred_date"','name="preferred_time"','id="enquiry-email-button"','id="enquiry-whatsapp-button"')))
check('Preferred consultation timing reaches WhatsApp', 'fields.preferredDate.value' in JS and 'fields.preferredTime.value' in JS)
check('No instant booking promise', 'not an instant booking' in HTML and 'confirmed personally by Joseph' in HTML)
check('All four social cards use the Jo Fit Coach display name', HTML.count('<small>Jo Fit Coach ↗</small>') == 4)
check('Nutrition card uses Josephs existing training photograph', 'src="assets/joseph-nutrition-fast.webp"' in HTML and 'src="assets/nutrition-coaching.svg"' not in HTML)
check('Social platforms include requested profiles', 'id=61594191249952' in HTML and '@getfitwithjo1' in HTML and 'instagram.com/jofitcoach' in HTML and 'linkedin.com/in/joseph-abraham-7b00b2191' in HTML and '>Threads</strong>' not in HTML)
check('Phone is visible and callable', 'class="header-phone"' in HTML and 'class="jo-mobile-actions"' in HTML and 'href="tel:+251986890425"' in HTML)
check('Payment details are omitted from the public pages', all(marker not in HTML + ABOUT for marker in ('id="payments"', 'data-copy-number=', 'payment-telebirr.svg', 'payment-cbe.png', 'payment-abyssinia.png')))
check('No unfinished placeholders or third-party media', all(s not in HTML.lower() for s in ('design preview','coach miki','swap for','add approved photos','your next real client story')))
check('No AI-assisted or illustrative placeholder images remain', all(s not in (HTML + ABOUT).lower() for s in ('ai-assisted', 'illustrative')))

check('Premium motion runtime is deployed', 'src="motion.js" defer' in HTML and 'src="motion.js" defer' in ABOUT and (ROOT/'motion.js').is_file())
check('Premium motion design is responsive and accessible', '.motion-ready .motion-reveal' in CSS and 'prefers-reduced-motion:reduce' in CSS)
check('Configurable video gallery and photo slots remain', HTML.count('<video ')==len(VIDEOS) and 'data-image-slot="gallery-04"' in HTML)
check('Motion JS supports accessible lightbox and service preselection', all(s in (ROOT/'motion.js').read_text(encoding='utf-8') for s in ('HTMLDialogElement','dialog.showModal()','serviceField.value = title','aria-valuenow')))
# Prevent appointment requests from silently using the wrong time zone.
check('Booking date uses Addis Ababa calendar day', "timeZone:'Africa/Addis_Ababa'" in JS and 'currentAddisDate()' in JS)
check('Booking date is refreshed and validated before submission', 'refreshPreferredDate();\n    if(!coachingForm.reportValidity())' in JS and 'fields.preferredDate.setCustomValidity' in JS)
check('No payment collection UI until payee verification', 'id="payments"' not in HTML and 'data-copy-number=' not in HTML)

check('Mobile menu keeps consultation CTA and hamburger accessible', 'class="mobile-book-link" href="#consultation"' in HTML and 'class="mobile-book-link" href="index.html#consultation"' in ABOUT and '.site-header .nav-action{display:none!important}' in CSS and '.site-header .menu-toggle{margin-left:auto;flex:0 0 44px' in CSS)
for name,ok,details in tests:
    print(('PASS' if ok else 'FAIL')+'  '+name+((': '+details) if details and not ok else ''))
print(f'\n{sum(ok for _,ok,_ in tests)}/{len(tests)} source checks passed')
sys.exit(0 if all(ok for _,ok,_ in tests) else 1)

