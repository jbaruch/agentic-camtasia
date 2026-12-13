use framework "Foundation"
use scripting additions

-- native_lua.applescript ACTION PROJECT EDITOR
-- empty: require no open documents. check: require PROJECT to be the only open
-- document (exit 3 while it is still loading). save/discard: confirm that, then save
-- and close it or close it unsaved. new returns the scratch document's window ID.
-- save-new and discard-new require that ID as a fourth argument.
-- Opening goes through LaunchServices because
-- AppleScript `open` can leave Camtasia's Opening window stalled.
on run argv
  if (count argv) < 3 then error "Pass the action, project path and exact running editor app path"
  set action to item 1 of argv
  set requestedPath to item 2 of argv
  set editorPath to item 3 of argv
  if action is "save-new" or action is "discard-new" then
    if (count argv) is not 4 then error "Pass the donor window ID"
    set scratchWindowID to item 4 of argv as integer
  else if (count argv) is not 3 then
    error "Pass the action, project path and exact running editor app path"
  end if
  set expectedURL to current application's NSURL's fileURLWithPath:requestedPath
  set expectedPath to (expectedURL's URLByResolvingSymlinksInPath()'s |path|()) as text
  using terms from application "Camtasia"
    with timeout of 60 seconds
      tell application editorPath
        set documentCount to count documents
        if action is "empty" or action is "new" then
          if documentCount is not 0 then error "Other Camtasia documents are open; stop and record the open-documents state as a residual before running a native Lua command"
          if action is "new" then
            make new document
            if (count documents) is not 1 then error "Expected only the new donor document to be open"
            repeat with windowID in (get id of every window)
              set candidateID to contents of windowID
              if exists document of window id candidateID then return candidateID as text
            end repeat
            error "Could not identify the new donor document's window"
          end if
          return requestedPath
        end if
        if documentCount is 0 and action is "check" then error "still loading" number 3
        if documentCount is not 1 then error "Expected only the requested project to be open"
        if action is "save-new" or action is "discard-new" then
          if not (exists document of window id scratchWindowID) then error "The donor document's window is no longer open"
          set scratchDocument to a reference to document of window id scratchWindowID
          set documentURL to path of scratchDocument
          if documentURL is not missing value and documentURL is not "" then error "Expected an untitled donor document"
          if action is "save-new" then
            set fileManager to current application's NSFileManager's defaultManager()
            if (fileManager's attributesOfItemAtPath:requestedPath |error|:(missing value)) is not missing value then error "Donor output already exists; choose a new bundle" number 9100
            try
              save scratchDocument in (POSIX file requestedPath)
            on error saveError number saveErrorNumber
              -- Transport errors can outlive this script. Report a definite
              -- failure only when save itself returned an application error.
              if (saveErrorNumber is greater than or equal to -1799 and saveErrorNumber is less than or equal to -1700) or saveErrorNumber is in {-600, -609} then error saveError number saveErrorNumber
              error saveError number 9100
            end try
          end if
          close scratchDocument saving no
          return requestedPath
        end if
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
