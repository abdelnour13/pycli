import tempfile
import subprocess
import numpy as np
import os
import json
from PIL import Image
from ansi2html import Ansi2HTMLConverter
from jinja2 import FileSystemLoader, Environment
from html2image import Html2Image

def generate(
    command : str,
    output  : str,
    cols    : int = 100
) -> None:

    HTML_TEMPLATE = "template.html"
    HTML_OUTPUT_FILE = "output.html"

    ### Execute command & capture ANSI ouput
    with tempfile.NamedTemporaryFile(mode="w") as f:

        cmd = ' '.join(["script", "-q", "-c", f'"stty cols {cols};{command}"', f.name])
        
        subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        with open(f.name, 'rb') as f:
            raw_output = f.read().decode('utf-8', errors='ignore')

    ### Convert To HTML
    convertor = Ansi2HTMLConverter(inline=True)
    converted = convertor.convert(raw_output, full=False)

    ### Clean text & post processing
    lines = converted.split("\n")
    lines = lines[1:-3]
    converted = "\n".join(lines)

    converted = converted.replace("✗ Error", "<span style='font-size: 13.25px;' >✗ Error</span>")
    converted = converted.replace("✗ Configuration Error", "<span style='font-size: 13.75px;' >✗ Configuration Error</span>")

    ### Insert to template    
    lines = [
        '{% extends "template.html" %}',
        '{% block content %}',
        f'$ {command}',
        converted,
        '{% endblock %}'
    ]

    with open(HTML_OUTPUT_FILE, "w") as f:
        f.write("\n".join(lines))

    env = Environment(loader=FileSystemLoader("."))
    template = env.get_template(name=HTML_OUTPUT_FILE)

    with open(HTML_OUTPUT_FILE, "w") as f:
        f.write(template.render())

    ### Take screenshot
    filename = os.path.basename(output)
    h2i = Html2Image()
    h2i.screenshot(html_file=HTML_OUTPUT_FILE, save_as=filename)

    ### Crop Image
    img = Image.open(fp=filename)
    img_array = np.array(img)

    a_channel = img_array[:,:,-1]
    rows, cols = np.argwhere(a_channel > 0.05).T

    img = img.crop((
        cols.min(), 
        rows.min(),
        cols.max(),
        rows.max()
    ))


    img.save(filename)

    os.rename(filename, output)
    os.remove(HTML_OUTPUT_FILE)

def main():

    SCRIPTS_DIR = os.path.join(".", "scripts")
    IMAGES_DIR = os.path.join(".", "images")

    with open("config.json") as f:
        config = json.load(f)

    for example_name, example_config in config.items():

        script_path = os.path.join(SCRIPTS_DIR, example_config['script'])
        output_path  = os.path.join(IMAGES_DIR,f'{example_name}.png')

        if not os.path.exists(script_path):
            print(f"Skipping {script_path}")
            continue

        generate(
            command=f"python3 {script_path} " + " ".join(example_config['args']),
            output=output_path,
        )

if __name__ == '__main__':
    main()