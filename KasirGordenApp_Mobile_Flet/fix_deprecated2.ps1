$base = "c:\Users\Acer Nitro\Documents\KasirGordenApp_Mobile_Flet"
$files = @(
    "main_mobile.py",
    "views_mobile\login_view.py",
    "views_mobile\dashboard_view.py",
    "views_mobile\inventory_view.py",
    "views_mobile\order_new_view.py",
    "views_mobile\order_history_view.py"
)

foreach ($f in $files) {
    $path = Join-Path $base $f
    if (Test-Path $path) {
        $content = Get-Content $path -Raw -Encoding UTF8
        $newContent = $content `
            -creplace 'ft\.alignment\.top_left',      'ft.Alignment.TOP_LEFT' `
            -creplace 'ft\.alignment\.top_right',     'ft.Alignment.TOP_RIGHT' `
            -creplace 'ft\.alignment\.top_center',    'ft.Alignment.TOP_CENTER' `
            -creplace 'ft\.alignment\.bottom_left',   'ft.Alignment.BOTTOM_LEFT' `
            -creplace 'ft\.alignment\.bottom_right',  'ft.Alignment.BOTTOM_RIGHT' `
            -creplace 'ft\.alignment\.bottom_center', 'ft.Alignment.BOTTOM_CENTER' `
            -creplace 'ft\.alignment\.center_left',   'ft.Alignment.CENTER_LEFT' `
            -creplace 'ft\.alignment\.center_right',  'ft.Alignment.CENTER_RIGHT' `
            -creplace 'ft\.alignment\.center',        'ft.Alignment.CENTER' `
            -creplace 'ft\.border_radius\.only',      'ft.BorderRadius.only' `
            -creplace 'page\.go\(',                   'page.push_route('
        Set-Content $path $newContent -NoNewline -Encoding UTF8
        Write-Host "Fixed: $f"
    } else {
        Write-Host "NOT FOUND: $f"
    }
}

Write-Host "Done!"
