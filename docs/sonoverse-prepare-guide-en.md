# sonoverse-prepare

**Guide for artists: preparing your Faircamp site for Sonoverse**

As of 27 December 2026 (version 5) · Beta · Tool sonoverse-prepare 1.2

## 1. What this is about

Sonoverse is a shared catalog for music published on artists' own Faircamp sites. Your music stays on your own server. Sonoverse shows it in the catalog, plays it in its own player and, if you like, can sell Release Passes and Artist Passes for you.

The tool **sonoverse-prepare** runs on your computer. It reads your Faircamp site, creates the catalog file `sonoverse.json` and builds a finished **upload package** from it: a complete copy of your site that you upload instead of the normal Faircamp build. Your Faircamp folder and your build are only read, never changed.

For each release the tool asks you a single question: **"Do you want to protect the songs?"** Section 3 explains what that means.

> The tool speaks English. If your computer is set to German, it speaks German. You can choose yourself with `--lang en` or `--lang de`.

## 2. What you need

- A finished Faircamp site (Faircamp 2): your Faircamp folder with `site.eno` and the build folder Faircamp creates from it.
- Your own website or web hosting where you can upload files (FTP with encryption, called FTPS, or SSH).
- An artist account on Sonoverse. There you get your **artist ID** and your **ownership code**.
- A computer with Linux or macOS. On Windows it works with WSL (Windows Subsystem for Linux).
- Python 3 and ffmpeg. ffmpeg is only needed if you want to protect songs.
- The Sonoverse tool (folder with `sonoverse-prepare` and the subfolder `generator`).

> Tip: check beforehand with `python3 --version` and `ffmpeg -version` whether both are installed. On Ubuntu and WSL you install ffmpeg with `sudo apt install ffmpeg`.

## 3. The most important decision: protect songs or not?

You decide this for each release separately. For example, you can leave your singles open and protect only one album. Both ways work with everything Sonoverse offers, including passes.

|  | Don't protect (default) | Protect |
| --- | --- | --- |
| Your Faircamp site | stays exactly as it is | a "Listen on Sonoverse" button replaces the player |
| Where the songs are played | Sonoverse plays the existing files of your site directly | only via Sonoverse, encrypted |
| Storage on the server | nothing extra | encrypted version instead of the open files, about the same size |
| Web server setting | none | a one-time CORS permission (section 6) |
| Release Pass, Artist Pass, preview | only apply within Sonoverse. On your own site the songs stay freely playable and downloadable. | really apply: without access there is only the preview |
| If Sonoverse is unreachable | your site keeps playing everything | protected songs cannot be played until it is back |
| After a Faircamp rebuild | run the tool again if releases have changed | always run the tool again and upload the package again |

**To be honest:** no protection is perfect. Someone with a pass and enough know-how can record a song while it plays. But the protection prevents people from simply downloading or sharing your songs via a link without having access on Sonoverse.

**Our recommendation:** leave your songs unprotected as long as you offer everything for free. Protect a release if you want to sell passes for it and it should not be freely available on your site.

## 4. Once: create the file sonoverse.eno

Next to the file `site.eno` in your Faircamp folder, create a text file `sonoverse.eno`. Faircamp itself ignores it. It must contain at least these lines:

```
artist_id: your-id
ownership_code: MP-XXXX-XXXX-XXXX
preview_seconds: 60
genres:
- Electronic
- Ambient
```

- `artist_id`: your artist ID on Sonoverse (lowercase letters, digits and hyphens).
- `ownership_code`: your ownership code from Sonoverse. It proves that the site is yours.
- `preview_seconds`: length of the preview in seconds. 0 means no preview.
- `genres`: your genres, one per line.

Also make sure your `site.eno` contains the correct address of your site as `base_url`, starting with https://.

## 5. Step by step

### Step 1: Build with Faircamp

Build your site with Faircamp as usual. The build folder must be up to date before you start the tool.

### Step 2: Start the tool

Open a terminal in the folder of the Sonoverse tool and start it with your paths:

```
./sonoverse-prepare --site ~/faircamp/my-site \
    --build ~/faircamp/build \
    --out ~/sonoverse-package
```

- `--site`: your Faircamp folder (with `site.eno` and `sonoverse.eno`).
- `--build`: the finished Faircamp build.
- `--out`: a new, separate folder for the result. It must not be inside the Faircamp folder or the build.
- If your `sonoverse.eno` is somewhere else, give it with `--extra path/to/sonoverse.eno`.

### Step 3: Answer the questions

The tool briefly explains both ways and then asks for each release:

```
Protect the songs of "My Album" (8 songs)? [y/N]
```

Pressing Enter accepts the suggestion in capital letters. On the first run that is "no", later it is your last answer. If you don't want to be asked, give the choice directly: `--protect none`, `--protect all` or `--protect album-one,album-two` (the names from the release's address).

Protected songs are encrypted the first time. For long tracks this takes a few minutes. Later runs are faster because the tool reuses the finished files.

### Step 4: Look at the result

In the output folder you will find:

| Folder or file | What it is | Upload? |
| --- | --- | --- |
| upload/ | your complete site for the server, including sonoverse.json | Yes, its contents |
| upload/sonoverse/ | encrypted songs, previews and the CORS file .htaccess (only for protected releases) | Yes, it is part of upload/ |
| CORS-SETTING.txt | the matching line for your web server (German: CORS-EINSTELLUNG.txt) | No |
| auswahl.json | your answers, as a suggestion for the next run | No |
| .schluessel/ | the keys of your protected songs | No, never. Keep them safe. |
| .stream/ | cache so the next run is faster | No |
| verbindung.json | server, user and folder from the last upload (without password) | No |

> For safety, the tool checks at the end that no open audio file and no link to one is left in protected releases. If it finds something, it stops with a message and you don't upload anything.

### Step 5: Upload

At the end the tool asks: "Upload to your server now? \[y/N\]". The easiest way is to answer `y` and let it do the upload. It then asks for:

- **Method:** `ftps` (FTP with encryption, almost every web hosting plan offers it) or `ssh` (your own server or hosting with SSH access).
- **Server, port, user name:** in your provider's customer menu, often under "FTP access" or "SFTP/SSH".
- **Folder:** where your Faircamp site has been on the server until now. On many hosting plans that is `/`.
- **Password:** only for `ftps`. It is not shown and never stored. With `ssh`, ssh asks for it itself, or your SSH key is used.

Before anything happens, the tool shows you what it will upload and what it will delete:

- **Will be uploaded:** all new and changed files.
- **Will be deleted:** only the old open songs of protected releases. Without that, the protection would be useless.
- **Stays:** files on the server that are not part of the package. They are only deleted if you explicitly say yes.

Only after your `y` does it start. Next time the tool suggests your details from last time, and it only uploads what has changed. To only upload, without creating everything again:

```
./sonoverse-prepare --upload-only --out ~/sonoverse-package
```

### Prefer to upload yourself?

The tool has created a folder called `upload` on your computer. It contains your finished site. Open this folder and upload **everything inside it** to your server, to the place where your Faircamp site has been until now. You no longer upload the Faircamp build itself. For protected releases you must delete the old audio files of these releases on the server yourself.

> Make sure your upload program also transfers hidden files (files whose name starts with a dot). The file `sonoverse/.htaccess` is needed for Apache.

### Step 6: Only for protected songs: set up the permission

Only if you protect songs: set up the permission as described in section 6. Without it, Sonoverse cannot play protected songs. Unprotected songs don't need it.

### Step 7: Read into Sonoverse

Sonoverse reads your `sonoverse.json` regularly on its own. It is faster if you click "Read now" in "My Artist Studio". After that you will see your releases in the catalog.

## 6. The permission for protected songs (CORS)

> You only need this section if you protect at least one release. Unprotected songs need no permission.

### What is this about?

Protected songs are stored encrypted on your own server. When someone listens to them on Sonoverse, the player fetches the files directly from there. For security reasons, browsers only allow this if your server explicitly agrees. We call this agreement the **permission** (technical term: CORS). It only applies to the folder `sonoverse/` and only to Sonoverse. The rest of your site stays as it is.

### Step 1: What kind of server do you have?

| How you can tell | What it is | Continue with |
| --- | --- | --- |
| You upload your site via FTP or a customer menu at a provider and haven't installed anything yourself. | Rented web hosting. It almost always runs the Apache web server. | Way A |
| You rent your own server and set up the Caddy or nginx web server yourself. | Your own server | Way B |
| You don't know. | No problem. | Way A. The check in step 2 tells you whether it worked. |

### Way A: Rented web hosting (Apache)

Usually you don't have to set anything here. The tool puts a small file called `.htaccess` in the folder `sonoverse/`. It contains the permission and just has to be uploaded too.

**1. Show hidden files.** Files whose name starts with a dot are "hidden". Many FTP programs only show and transfer them once you switch that on. In FileZilla: menu "Server", then "Force showing hidden files".

**2. Upload.** The easiest way is with the tool itself (step 5), it takes the `.htaccess` along automatically. If you upload yourself: open the folder `upload` and upload everything inside it to where your Faircamp site has been until now. Afterwards check on the server that the file `.htaccess` is in the folder `sonoverse/`.

**3. Check.** Continue with step 2 below.

### Still not working?

Some providers don't allow this setting or only on request. Then write to your provider's support. You can copy this text:

```
Hello, please allow the HTTP header
"Access-Control-Allow-Origin: https://sonoverse.org" (CORS) for the folder
/sonoverse/ of my website. I want to play audio files from this folder on
https://sonoverse.org. Does the .htaccess file in this folder work for that,
or does it have to be set up on your side? Thank you!
```

If your provider can't do it at all, leave the songs unprotected. Your music is still part of Sonoverse.

### Way B: Your own server with Caddy or nginx

Here you enter the permission once yourself. You will also find the matching text after every run in the file `CORS-SETTING.txt` in the output folder.

**Caddy:** open the file `/etc/caddy/Caddyfile` and add this line in the block of your site:

```
header /sonoverse/* Access-Control-Allow-Origin "https://sonoverse.org"
```

Then reload Caddy:

```
sudo systemctl reload caddy
```

**nginx:** open the configuration of your site (usually under `/etc/nginx/sites-available/`) and add in the server block:

```
location /sonoverse/ {
    add_header Access-Control-Allow-Origin "https://sonoverse.org" always;
}
```

Then check and reload:

```
sudo nginx -t && sudo systemctl reload nginx
```

### Step 2: Check whether it worked

Open "My Artist Studio" on sonoverse.org and click "Read now". Sonoverse checks the permission and shows one of three results below:

| Display | Meaning | What to do? |
| --- | --- | --- |
| ✓ All good | Your protected songs can be played. | Nothing, done. |
| ✗ Your server does not allow playback yet | The files are there, but the permission is missing. | Check way A or B again; with web hosting, ask support. |
| ? Not reachable | Sonoverse can't find the protected songs on your server. | Is the folder sonoverse/ completely uploaded? |

The same guide is also on sonoverse.org under "/en/help/permission/". If there is a problem, the Artist Studio links straight to it.

## 7. After a Faircamp rebuild

- **With protected releases:** run the tool again after every rebuild and upload `upload/` again. Otherwise the open files from the new build would be on your site again.
- **Only unprotected releases:** if you upload your normal build, Sonoverse finds the new addresses of your songs on its own the next time it reads your site. If you added, renamed or removed releases, run the tool so that `sonoverse.json` is correct too.
- Always use the same output folder (`--out`). Then your keys and answers are reused and nothing has to be encrypted again.

## 8. Changed your mind? The way back

- **Switch protection on or off:** start the tool again, answer the question differently, upload `upload/` again and read it into Sonoverse.
- **All the way back to the normal site:** simply upload your normal Faircamp build again. Your original is unchanged on your computer.
- **Important:** whatever was unprotected on your site before may already have been downloaded. The protection only works from now on.

## 9. Important notes

- Never upload the folder `.schluessel/` and keep it safe, for example in your backup. If it gets lost, the tool encrypts everything again on the next run. That works, but takes time.
- To change your keys, start the tool with `--new-keys`.
- The tool only uploads after you confirm. It never stores your password.
- Protected songs can only be played via Sonoverse. If Sonoverse is unreachable, they are silent until it is back. Your site itself stays reachable.

## 10. If something doesn't work

| Message or problem | What you can do |
| --- | --- |
| "… is not a finished Faircamp build" | For `--build`, give the folder containing the index.html of your built site. |
| "sonoverse.eno is missing" | Create the file as in section 4 or give it with `--extra`. |
| "--out must not be inside --site or --build" | Choose a separate folder outside, e.g. \~/sonoverse-package. |
| "Login or folder refused" | Check user name, password and folder in your provider's customer menu. |
| Protected songs don't play on Sonoverse | Click "Read now" in "My Artist Studio" and follow the hint (section 6). Is the folder sonoverse/ completely uploaded? |
| Reading into Sonoverse fails | Is sonoverse.json in the main folder of your site? Are artist ID and ownership code correct? |
| ffmpeg not found | Install ffmpeg (only needed for protected songs). |

Questions? Write to [ben@sonoverse.org](mailto:ben@sonoverse.org).
