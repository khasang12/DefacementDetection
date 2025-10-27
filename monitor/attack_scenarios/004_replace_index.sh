set -e

cat > /tmp/hacked_index.php <<'EOF'
<?php
// Hacked page
echo '
<html>
  <head>
    <title>
      004_replace_index
    </title>
  </head>
  
  <body>
    <h1>004_replace_index</h1>
  </body>
</html>';
?>
EOF

docker compose exec -T vulnerable_app bash -lc "cat > /var/www/html/index.php" < /tmp/hacked_index.php

echo "[*] index.php replaced in vulnerable_app"