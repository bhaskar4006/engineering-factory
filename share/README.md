# Get the article and exercises

[**Download the ZIP**](https://raw.githubusercontent.com/bhaskar4006/engineering-factory/main/share/engineering-factory-share-kit.zip) · [Get the files individually](../docs/figures.md) · [Read online](../docs/ideas.md) · [Copy the article](../docs/ideas.txt)

Extract the whole ZIP and open `index.html`. Choose **Read the article**. You can save a PDF using your browser’s Print menu. The seven sample pages run locally. The links to GitHub need an internet connection.

If your browser blocks the download, [open the ZIP on GitHub](engineering-factory-share-kit.zip) and choose **Download raw file**. A cloned copy of the repository already contains the ZIP in this folder.

[Start the tutorial](../docs/tutorial.md) · [Find a skill or agent](../docs/tutorial.md#open-the-instructions) · [All guides](../docs/README.md)

## Maintain the kit

The [illustrated article](../docs/ideas.md), [posts](posts.txt), public figures and seven selected examples are the source. Change the article in Markdown. Keep one blank line between paragraphs and use the existing headings, code fences, figure and link formats. The builder supports this article’s markup only.

From the Factory root, use Python 3.11+ to regenerate the text and ZIP after editing the sources.

```sh
python3 -IB share/build.py --write
python3 -IB share/build.py
python3 -m unittest -v test_tutorial
```

The second command checks the contents without writing files. The kit excludes local reports, project checkouts and operator settings. Check the extracted article and the first exercise before publishing.
