use framework "Foundation"
use scripting additions

-- native_lua.applescript ACTION PROJECT EDITOR
-- empty: require no open documents. check: require PROJECT to be the only open
-- document (exit 3 while it is still loading). save/discard: confirm that, then save
-- and close it or close it unsaved. Opening goes through LaunchServices because
-- AppleScript `open` can leave Camtasia's Opening window stalled.
on run argv
  if (count argv) is not 3 then error "Pass the action, project path and exact running editor app path"
  set action to item 1 of argv
  set requestedPath to item 2 of argv
  set editorPath to item 3 of argv
  set expectedURL to current application's NSURL's fileURLWithPath:requestedPath
  set expectedPath to (expectedURL's URLByResolvingSymlinksInPath()'s |path|()) as text
  using terms from application "Camtasia"
    with timeout of 60 seconds
      tell application editorPath
        set documentCount to count documents
        if action is "empty" then
          if documentCount is not 0 then error "Other Camtasia documents are open; stop and record the open-documents state as a residual before running a native Lua command"
          return requestedPath
        end if
        if documentCount is 0 and action is "check" then error "still loading" number 3
        if documentCount is not 1 then error "Expected only the requested project to be open"
        set documentURL to path of document 1
      end tell
      set actualURL to current application's NSURL's URLWithString:documentURL
      set actualPath to (actualURL's URLByResolvingSymlinksInPath()'s |path|()) as text
      if actualPath is not expectedPath then error "Camtasia's open document is not the requested project; nothing was saved"
      tell application editorPath
        if action is "save" then
          save document 1
          close document 1 saving no
        else if action is "discard" then
          close document 1 saving no
        else if action is not "check" then
          error "Unknown action " & action
        end if
      end tell
    end timeout
  end using terms from
  return requestedPath
end run
