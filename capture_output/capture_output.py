import argparse
import tempfile
import subprocess
import numpy as np
import os
from PIL import Image
from ansi2html import Ansi2HTMLConverter
from jinja2 import FileSystemLoader, Environment
from html2image import Html2Image

def main():

    HTML_OUTPUT_FILE = "output.html"

    ### Parse arguments
    parser = argparse.ArgumentParser()

    parser.add_argument("-c", type=str, required=True)
    parser.add_argument("-o", type=str, required=False, default="screenshot.png")
    parser.add_argument("--cols", type=int, required=False, default=100)

    args = dict(**vars(parser.parse_args()))

    ### Execute command & capture ANSI ouput
    with tempfile.NamedTemporaryFile(mode="w") as f:

        cmd = ' '.join(["script", "-q", "-c", f'"stty cols {args['cols']};{args['c']}"', f.name])
        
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
        f'$ {args["c"]}',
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
    filename = os.path.basename(args['o'])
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

    os.rename(filename, args['o'])
    os.remove(HTML_OUTPUT_FILE)

if __name__ == '__main__':
    main()