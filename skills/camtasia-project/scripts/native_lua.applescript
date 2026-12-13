use framework "Foundation"
use scripting additions

-- native_lua.applescript ACTION PROJECT EDITOR
-- empty: require no open documents. check: require PROJECT to be the only open
-- document (exit 3 while it is still loading). save/discard: confirm that, then save
-- and close it or close it unsaved. The donor actions use a sole untitled document.
-- Opening goes through LaunchServices because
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
        if action is "empty" or action is "new" then
          if documentCount is not 0 then error "Other Camtasia documents are open; stop and record the open-documents state as a residual before running a native Lua command"
          if action is "new" then make new document
          return requestedPath
        end if
        if documentCount is 0 and action is "check" then error "still loading" number 3
        if documentCount is not 1 then error "Expected only the requested project to be open"
        set documentURL to path of document 1
        if action is "save-new" or action is "discard-new" then
          if documentURL is not missing value and documentURL is not "" then error "Expected an untitled donor document"
          if action is "save-new" then
            set fileManager to current application's NSFileManager's defaultManager()
            if (fileManager's fileExistsAtPath:requestedPath) as boolean then error "Donor output already exists; choose a new bundle"
            save document 1 in (POSIX file requestedPath)
          end if
          close document 1 saving no
          return requestedPath
        end if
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
