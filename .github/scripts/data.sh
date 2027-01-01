# Shared by the workflows (source it): keeps the scan data on the "data" branch instead of main.
#
# The data branch is always ONE commit with no parent, replaced (force-pushed) at every save, like the
# "live" branch of livecharts.yml. So the 2-15 minute updates never pile up in the history of main,
# and main only gets a commit (and a Netlify / GitHub Pages build) when the code or the site changes.
#
# Several workflows save at the same time. Each save starts from the latest data commit, swaps in only
# its own files and pushes with --force-with-lease, so a save that raced with another one is refused
# and simply tried again on top of it: no workflow ever wipes another workflow's files.
#
# Because a force-push keeps no history, the last data commit of the previous day (IST) is kept on the
# "data-prev" branch, as a fallback if a bad save ever breaks a file.
#
#   code_update                 get the latest scripts from main (picks up code you push during the day)
#   data_pull  PATH...          copy the latest saved PATHs from the data branch into the work folder
#   data_push  "message" PATH...  save PATHs to the data branch (the branch's other files are kept)

DATA_BRANCH=data
# Every data path. The first save (when the data branch does not exist yet) copies all of them from main,
# so no page loses its data during the switch.
DATA_FILES="results.json charts.json journal.json history.json base.json top5.json swing.json intraday50.json intraday50_hist.json ohlc options.json commodities.json morning.json portfolio.json"

_data_fetch() {
  git fetch -q --depth=1 origin "+refs/heads/$DATA_BRANCH:refs/remotes/origin/$DATA_BRANCH" 2>/dev/null
}

code_update() {
  { git fetch -q origin main && git reset -q --hard origin/main; } || echo "NOTE: could not get the latest code from main, using the current copy"
}

data_pull() {
  _data_fetch || { echo "data branch not found yet: using the copies on main"; return 0; }
  local p
  for p in "$@"; do
    if git cat-file -e "refs/remotes/origin/$DATA_BRANCH:$p" 2>/dev/null; then
      rm -rf -- "$p"
      git archive "refs/remotes/origin/$DATA_BRANCH" -- "$p" | tar -x
    fi
  done
}

# A path is only saved if all its .json files can be read; a broken file is skipped so the last good copy stays.
_data_ok() {
  local f
  for f in $(find "$1" -type f -name '*.json' 2>/dev/null); do
    python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$f" 2>/dev/null || { echo "WARNING: $f is not valid JSON, not saved"; return 1; }
  done
}

data_push() {
  local msg=$1; shift
  local i old paths tree commit p oldday
  for i in 1 2 3 4 5 6; do
    old=""
    _data_fetch && old=$(git rev-parse "refs/remotes/origin/$DATA_BRANCH")
    paths="$*"
    export GIT_INDEX_FILE=/tmp/data-branch.$$.idx
    rm -f "$GIT_INDEX_FILE"
    if [ -n "$old" ]; then
      git read-tree "$old"
    else
      echo "Creating the data branch from the copies on main"
      paths="$DATA_FILES $*"
    fi
    for p in $paths; do
      [ -e "$p" ] || continue
      _data_ok "$p" || continue
      git rm -r -q -f --cached --ignore-unmatch -- "$p"
      git add -f -- "$p"
    done
    tree=$(git write-tree)
    unset GIT_INDEX_FILE
    if [ -n "$old" ] && [ "$tree" = "$(git rev-parse "$old^{tree}")" ]; then
      return 0                                   # nothing changed
    fi
    commit=$(git commit-tree "$tree" -m "$msg")
    if git push -q --force-with-lease="refs/heads/$DATA_BRANCH:$old" origin "$commit:refs/heads/$DATA_BRANCH"; then
      # first save of a new day (IST): keep yesterday's last data commit on "data-prev"
      if [ -n "$old" ]; then
        oldday=$(TZ=Asia/Kolkata git log -1 --date=format-local:%F --format=%cd "$old")
        if [ "$oldday" != "$(TZ=Asia/Kolkata date +%F)" ]; then
          # a new commit of the same files (pushing $old itself is refused: it came from a shallow fetch)
          commit=$(git commit-tree "$old^{tree}" -m "data at the end of $oldday")
          git push -q -f origin "$commit:refs/heads/data-prev" || echo "NOTE: could not update data-prev"
        fi
      fi
      return 0
    fi
    sleep $(( 3 + RANDOM % 5 ))                  # another workflow saved first: try again on top of its save
  done
  echo "NOTE: could not save $* to the data branch this round"
  return 1
}
