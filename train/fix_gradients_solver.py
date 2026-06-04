import re

with open('../solver.html', 'r') as f:
    css = f.read()

# Replace any gradients or glowing borders
css = re.sub(r'background:\s*radial-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'background-image:\s*linear-gradient[^;]+;', 'background: none;', css)
css = re.sub(r'mask-image:\s*radial-gradient[^;]+;', '', css)

# Fix text gradients
css = re.sub(r'background:\s*linear-gradient[^;]+;\s*-webkit-background-clip:\s*text;\s*-webkit-text-fill-color:\s*transparent;\s*background-clip:\s*text;', 'color: var(--green);', css)

# Fix other linear gradients
css = re.sub(r'background:\s*linear-gradient[^;]+;', 'background: var(--green);', css)
css = re.sub(r'background:\s*repeating-linear-gradient[^;]+;', 'background: rgba(255, 255, 255, 0.05);', css)

with open('../solver.html', 'w') as f:
    f.write(css)
