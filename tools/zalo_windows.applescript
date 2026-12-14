-- Liệt kê nhanh các cửa sổ của Zalo / ZaloCall (không quét sâu)
tell application "System Events"
	set out to ""
	repeat with pn in {"Zalo", "ZaloCall", "ZaloCap"}
		if exists process pn then
			set out to out & pn & ": "
			repeat with w in windows of process pn
				try
					set {x, y} to position of w
					set {ww, hh} to size of w
					set out to out & "[" & (name of w as text) & " " & x & "," & y & " " & ww & "x" & hh & "] "
				end try
			end repeat
			set out to out & linefeed
		else
			set out to out & pn & ": (không chạy)" & linefeed
		end if
	end repeat
	return out
end tell
