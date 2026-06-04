import re

with open('../index.html', 'r') as f:
    css = f.read()

# Remove glowing spheres
css = re.sub(r'background:\s*radial-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'background-image:\s*linear-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'mask-image:\s*radial-gradient[^;]+;', '', css)

# Fix text gradients
def fix_text_gradient(match):
    return 'color: var(--green);'

css = re.sub(r'background:\s*linear-gradient[^;]+;\s*-webkit-background-clip:\s*text;\s*-webkit-text-fill-color:\s*transparent;\s*background-clip:\s*text;', 'color: var(--green);', css)

# Fix other linear gradients (like btn hover, feat-card border, loader)
css = re.sub(r'background:\s*linear-gradient[^;]+;', 'background: var(--green);', css)
css = re.sub(r'background:\s*repeating-linear-gradient[^;]+;', 'background: rgba(255, 255, 255, 0.05);', css)

with open('../index.html', 'w') as f:
    f.write(css)
