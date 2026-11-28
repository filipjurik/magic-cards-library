# Contributing a template

## The easy way (from the card)

1. In the Magic Cards editor choose **Library → Export**, fill in the details and press **Create template**.
2. Press **Share to community**, enter your GitHub username, pick a license and confirm.
3. GitHub opens with the file ready. Click **Commit changes…**, then **Propose changes** and **Create pull request**.

A maintainer reviews the pull request. Once it is merged, the template appears in **Library → Community** for everyone.

## The manual way

1. In the Magic Cards editor choose **Library → Export** and save the `.json` file.
2. Fork this repository.
3. Add your files:
   ```
   templates/<your-github-username>/<template-id>/template.json
   templates/<your-github-username>/<template-id>/preview.png   (optional, recommended)
   ```
4. Open a pull request.

## Rules

- `meta.id` is lowercase letters, digits and dashes, unique within your folder.
- `meta.author` must match your GitHub username and folder name.
- Set `meta.license` (e.g. `MIT`, `CC-BY-4.0`). By submitting you confirm you may share the file under that license.
- Use entity **slots** instead of your real entities (the export does this for you). Never include tokens, personal URLs, locations or private images.
- Embedded images: max 400 kB each, 2 MB per file. Preview: PNG, max 300 kB.
- Templates with JavaScript templates (`[[[ ]]]`), risky actions (lock, alarm, script, shell_command, `homeassistant.*`, URLs) or external addresses are reviewed by a human before merge.
- To update a template, raise `meta.version` (see below).

## Updating your template

Use **Library → Export** again with the same name, then the **Update card / Update object** button. GitHub opens the file in edit mode: select everything, paste the new content, then *Commit changes… → Create a new branch… → Propose changes → Create pull request*. The new `meta.version` must be higher than the current one.

You can only change files in your own folder `templates/<your-github-username>/`. An automatic check compares the account that opened the pull request with the folder name, and rejects changes to someone else's template, to `index.json`, or to scripts and workflows (only the repository owner may change those).

## Removing a template

Open a pull request that deletes `templates/<author>/<id>/`. After it is merged the template disappears from the catalog. Note that the file stays in the git history, so never publish anything private.

Automated checks (schema, unique id, size, private data) will run on every pull request once the CI workflow is added.
