import re

with open('d:/CDS/cds-emergency-system/dashboard/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

pattern = re.compile(r'<!-- -{66} -->\n\s*<!-- VIEW 3: SYSTEM MANAGEMENT DASHBOARD\s*-->\n\s*<!-- -{66} -->\n\s*<section class=\"view-section\" id=\"view-system\">.*?</section>', re.DOTALL)
replacement = '<!-- System Management is a separate application. Not accessible from Emergency Operations. -->'

new_content = pattern.sub(replacement, content, count=1)

with open('d:/CDS/cds-emergency-system/dashboard/index.html', 'w', encoding='utf-8') as f:
    f.write(new_content)
