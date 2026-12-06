# Complete JYU website deployment

This replaces the Lab-only patch. The personal website repository is canonical.
GitHub Actions builds all six languages, the complete Hugo website and React using
the JYU base URL, validates internal links, and packages only generated public files.

Download the newest successful **JYU-full-website** artifact from the Actions workflow
"Build complete JYU website package". Sign in to GitHub first. Unzip the outer ZIP;
keep site.zip, jyu_sync.py and JYU_Full_Website_Sync.sh together.

Connect JYU VPN, then in Terminal (adjust the folder name if necessary):

```bash
cd ~/Downloads/JYU-full-website
bash JYU_Full_Website_Sync.sh --preview
bash JYU_Full_Website_Sync.sh --apply
bash JYU_Full_Website_Sync.sh --verify
```

Preview compares decoded file SHA-256 values and writes no public files. It lists
new/changed files. Apply creates a private exact-byte backup, uses atomic replacement
per file, preserves gzip on existing files and infers compression for new text files
from existing files of the same type. Unrelated files and .htaccess are not modified.
All manifest files are checked on disk and critical home/Lab/Daily/data endpoints
are checked via HTTPS. If a check fails, attempted changes are rolled back; unrelated
concurrent edits are never overwritten. This is not a globally atomic site switch.
Backups are incremental and intentionally retained. New empty directories may remain
after rollback. For explicit rollback use the printed private backup basename:

```bash
bash JYU_Full_Website_Sync.sh --rollback jyu-full-backup-XXXXXXXX
```

Do not rerun the previous Lab-only patch or edit HTML manually.
Daily fetches the GitHub-hosted live database automatically after deployment;
no daily SSH update is necessary. A local archive is retained as a fallback.
Future static software/data changes require a new artifact and apply.
No SSH passwords are stored in GitHub or in this package.
