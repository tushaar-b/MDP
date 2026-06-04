import re

with open('../style.css', 'r') as f:
    css = f.read()

# Replace any radial gradients or background-image linear-gradients
css = re.sub(r'background:\s*radial-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'background-image:\s*linear-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'mask-image:\s*radial-gradient[^;]+;', '', css)

# Fix text gradients
css = re.sub(r'background:\s*linear-gradient[^;]+;\s*-webkit-background-clip:\s*text;\s*-webkit-text-fill-color:\s*transparent;\s*background-clip:\s*text;', 'color: var(--green);', css)

# Fix other linear gradients
css = re.sub(r'background:\s*linear-gradient[^;]+;', 'background: var(--bg-hover);', css)
css = re.sub(r'background:\s*repeating-linear-gradient[^;]+;', 'background: var(--bg-hover);', css)

with open('../style.css', 'w') as f:
    f.write(css)
