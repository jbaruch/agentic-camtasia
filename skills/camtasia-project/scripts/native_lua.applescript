use framework "Foundation"
use scripting additions

-- native_lua.applescript ACTION PROJECT EDITOR
-- empty: require no open documents. check: require PROJECT to be the only open
-- document (exit 3 while it is still loading). save/discard: confirm that, then save
-- and close it or close it unsaved. new returns the scratch window and project IDs.
-- discard-path: close the matching PROJECT unsaved even with other documents open.
-- save-new and discard-new require those IDs as the fourth and fifth arguments.
-- adopt PROJECT EDITOR OUTPUT: verify the staged template marker and exact
-- editor build, open the staged copy in the empty editor, save a separate
-- editable copy, and discard the original.
-- Opening goes through LaunchServices because
-- AppleScript `open` can leave Camtasia's Opening window stalled.
on run argv
  if (count argv) < 3 then error "Pass the action, project path and exact running editor app path"
  set action to item 1 of argv
  set requestedPath to item 2 of argv
  set editorPath to item 3 of argv
  if action is "adopt" then
    if (count argv) is not 4 then error "Pass the template-derived project, exact editor app path and new output path"
    return my adoptProject(requestedPath, editorPath, item 4 of argv)
  else if action is "save-new" or action is "discard-new" then
    if (count argv) is not 5 then error "Pass the donor window and project IDs"
    set scratchWindowID to item 4 of argv as integer
    set scratchProjectID to item 5 of argv as integer
  else if (count argv) is not 3 then
    error "Pass the action, project path and exact running editor app path"
  end if
  set expectedURL to current application's NSURL's fileURLWithPath:requestedPath
  set expectedPath to (expectedURL's URLByResolvingSymlinksInPath()'s |path|()) as text
  set ownershipError to "Donor ownership unverified. Preserve the open document state and inspect the donor session"
  using terms from application "Camtasia"
    with timeout of 60 seconds
      tell application editorPath
        set documentCount to count documents
        if action is "empty" or action is "new" then
          if documentCount is not 0 then error "Other Camtasia documents are open; stop and record the open-documents state as a residual before running a native Lua command"
          if action is "new" then
            set createdDocument to make new document
            try
              set scratchProjectID to id of project of createdDocument
              if scratchProjectID is not missing value and (count documents) is 1 then
                repeat with windowID in (get id of every window)
                  set candidateID to contents of windowID
                  if exists document of window id candidateID then
                    if id of project of document of window id candidateID is scratchProjectID then
                      return (candidateID as text) & " " & (scratchProjectID as text)
                    end if
                  end if
                end repeat
              end if
            on error lookupError number lookupNumber
              error (ownershipError & ". " & lookupError) number lookupNumber
            end try
            error ownershipError
          end if
          return requestedPath
        end if
        if documentCount is 0 and action is "check" then error "still loading" number 3
        if action is "discard-path" then
          return my discardPath(requestedPath, expectedPath, editorPath)
        end if
        if action is "save-new" or action is "discard-new" then
          if documentCount is not 1 then error ownershipError
          set scratchDocument to a reference to document of window id scratchWindowID
          try
            set actualProjectID to id of project of scratchDocument
            set documentURL to path of scratchDocument
          on error lookupError number lookupNumber
            error (ownershipError & ". " & lookupError) number lookupNumber
          end try
          if actualProjectID is not scratchProjectID then error ownershipError
          if documentURL is not missing value and documentURL is not "" then error ownershipError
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
        if documentCount is not 1 then error "Expected only the requested project to be open"
        set documentURL to path of document 1
      end tell
      set actualPath to my resolvedDocumentPath(documentURL)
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

on adoptProject(requestedPath, editorPath, outputPath)
  set recovery to "Follow Serialized native work and stability in references/native-verification.md before retrying"
  set expectedURL to current application's NSURL's fileURLWithPath:requestedPath
  set expectedPath to (expectedURL's URLByResolvingSymlinksInPath()'s |path|()) as text
  set savePath to my requireNewOutput(outputPath, expectedPath)
  my preflightAdoption(expectedPath, editorPath)
  try
    using terms from application "Camtasia"
      with timeout of 60 seconds
        tell application editorPath
          if (count documents) is not 0 then error "Other Camtasia documents are open. Start adopt with an empty editor"
        end tell
        do shell script "/usr/bin/open -a " & quoted form of editorPath & " " & quoted form of expectedPath
        set deadline to (current date) + 30
        repeat
          set documentURL to my adoptionDocument(expectedPath, editorPath)
          if documentURL is not missing value then exit repeat
          if (current date) is greater than or equal to deadline then error "Timed out opening the template-derived project. " & recovery
          delay 1
        end repeat
        -- Give Camtasia time to analyze the template media before Save As.
        delay 8
        set documentURL to my adoptionDocument(expectedPath, editorPath)
        if documentURL is missing value then error "The template-derived project is no longer open. " & recovery
        considering case
          if my requireNewOutput(outputPath, expectedPath) is not savePath then error "Adopt output location changed. " & recovery
        end considering
        tell application editorPath
          save (first document whose path is documentURL) in (POSIX file savePath)
        end tell
        my discardPath(requestedPath, expectedPath, editorPath)
      end timeout
    end using terms from
  on error errorText number errorNumber
    if errorNumber is -1712 then error ("Camtasia adopt timed out. " & recovery) number errorNumber
    error errorText number errorNumber
  end try
  return savePath
end adoptProject

on preflightAdoption(projectPath, editorPath)
  set stageError to "Adopt requires an intact staged .cmproj. Run bundles.py template and pass its output"
  if projectPath does not end with ".cmproj" then error stageError
  set markerPath to quoted form of (projectPath & "/.agentic-template.json")
  set documentPath to quoted form of (projectPath & "/project.tscproj")
  try
    do shell script "test -f " & markerPath & " && test ! -L " & markerPath & " && test -f " & documentPath & " && test ! -L " & documentPath
    set schemaVersion to do shell script "/usr/bin/plutil -extract schema_version raw -expect integer -o - " & markerPath
    set expectedHash to do shell script "/usr/bin/plutil -extract projectSha256 raw -expect string -o - " & markerPath
    set checksum to do shell script "/usr/bin/shasum -a 256 < " & documentPath
  on error
    error stageError
  end try
  considering case
    if schemaVersion is not "1" then error stageError
    if expectedHash is not text 1 thru 64 of checksum then error "Staged project.tscproj SHA-256 changed. Run bundles.py template to restage it"
  end considering

  set buildError to "Adopt requires Camtasia Mac 2027.0.2 (build 2027.147). Pass the verified editor app path"
  set infoPath to editorPath & "/Contents/Info.plist"
  set info to current application's NSDictionary's dictionaryWithContentsOfFile:infoPath
  if info is missing value then error buildError
  considering case
    repeat with requiredField in {{"CFBundleIdentifier", "com.techsmith.camtasia"}, {"CFBundleExecutable", "Camtasia"}, {"CFBundleShortVersionString", "2027.0.2"}, {"CFBundleVersion", "2027.147"}}
      set actualValue to info's objectForKey:(item 1 of requiredField)
      if actualValue is missing value then error buildError
      if not (actualValue's isKindOfClass:(current application's NSString)) then error buildError
      if (actualValue as text) is not (item 2 of requiredField) then error buildError
    end repeat
  end considering
end preflightAdoption

on adoptionDocument(expectedPath, editorPath)
  using terms from application "Camtasia"
    tell application editorPath
      set openPaths to get path of every document
    end tell
  end using terms from
  if (count openPaths) is 0 then return missing value
  if (count openPaths) is not 1 then error "Expected only the template-derived project to be open"
  set documentURL to item 1 of openPaths
  set actualPath to my resolvedDocumentPath(documentURL)
  if actualPath is missing value then return missing value
  considering case
    if actualPath is not expectedPath then error "Camtasia opened a different project. Verify the exact editor and project paths"
  end considering
  return documentURL
end adoptionDocument

on requireNewOutput(outputPath, stagedPath)
  set requestedOutput to current application's NSString's stringWithString:outputPath
  set outputName to (requestedOutput's lastPathComponent()) as text
  ignoring case
    if outputName does not end with ".cmproj" then error "Adopt requires a new .cmproj output path"
  end ignoring
  set parentPath to (requestedOutput's stringByDeletingLastPathComponent()) as text
  if parentPath does not start with "/" then set parentPath to "./" & parentPath
  -- Resolve the existing parent physically, leaving the new basename untouched.
  set canonicalParent to do shell script "CDPATH=; cd -P -- " & quoted form of parentPath & " && printf '%s' \"$PWD\"" without altering line endings
  set ancestor to current application's NSString's stringWithString:canonicalParent
  set canonicalOutput to (ancestor's stringByAppendingPathComponent:outputName) as text
  ignoring case
    repeat while (ancestor as text) is not "/"
      if (ancestor as text) is stagedPath then error "Adopt output must be outside the staged project. Choose a separate .cmproj path"
      if ((ancestor's pathExtension()) as text) is "cmproj" then error "Adopt output must be outside existing .cmproj bundles. Choose a separate .cmproj path"
      set ancestor to ancestor's stringByDeletingLastPathComponent()
    end repeat
  end ignoring
  set quotedPath to quoted form of canonicalOutput
  do shell script "if [ -e " & quotedPath & " ] || [ -L " & quotedPath & " ]; then echo occupied; fi"
  if result is "occupied" then error "Adopt output already exists. Choose a new .cmproj path"
  return canonicalOutput
end requireNewOutput

on discardPath(requestedPath, expectedPath, editorPath)
  using terms from application "Camtasia"
    tell application editorPath
      repeat with openPath in (get path of every document)
        set documentURL to contents of openPath
        considering case
          if my resolvedDocumentPath(documentURL) is expectedPath then
            close (first document whose path is documentURL) saving no
            return requestedPath
          end if
        end considering
      end repeat
    end tell
  end using terms from
  error "No open Camtasia document matches " & requestedPath & ". Verify the project path and open documents"
end discardPath

on resolvedDocumentPath(documentURL)
  if documentURL is missing value or documentURL is "" then return missing value
  set actualURL to current application's NSURL's URLWithString:documentURL
  set resolvedPath to actualURL's URLByResolvingSymlinksInPath()'s |path|()
  if resolvedPath is missing value then return missing value
  return resolvedPath as text
end resolvedDocumentPath
