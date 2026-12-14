-- Ghi cây giao diện của Zalo ra stderr (từng dòng, để không mất dữ liệu nếu bị ngắt)
on pad(n)
	set s to ""
	repeat n times
		set s to s & "  "
	end repeat
	return s
end pad

on walk(el, depth)
	if depth > 14 then return
	tell application "System Events"
		try
			set kids to UI elements of el
		on error
			return
		end try
		repeat with k in kids
			set r to ""
			set n to ""
			set d to ""
			set p to ""
			try
				set r to role of k
			end try
			try
				set n to name of k as text
			end try
			try
				set d to description of k as text
			end try
			try
				set xy to position of k
				set p to ((item 1 of xy) as text) & "," & ((item 2 of xy) as text)
			end try
			log (my pad(depth)) & r & " | name=" & n & " | desc=" & d & " | pos=" & p
			my walk(k, depth + 1)
		end repeat
	end tell
end walk

tell application "System Events"
	log "PROCESSES: " & ((name of every process whose name contains "alo") as text)
	set procs to every process whose name contains "alo"
	repeat with pr in procs
		log "== PROCESS " & (name of pr) & " / " & (bundle identifier of pr)
		try
			set value of attribute "AXManualAccessibility" of pr to true
			log "AXManualAccessibility = true"
		on error e
			log "AXManualAccessibility lỗi: " & e
		end try
		delay 1
		repeat with w in windows of pr
			set wn to ""
			try
				set wn to name of w as text
			end try
			set xy to position of w
			set sz to size of w
			log "WINDOW [" & wn & "] pos=" & ((item 1 of xy) as text) & "," & ((item 2 of xy) as text) & " size=" & ((item 1 of sz) as text) & "x" & ((item 2 of sz) as text)
			my walk(w, 1)
		end repeat
	end repeat
	log "XONG"
end tell
