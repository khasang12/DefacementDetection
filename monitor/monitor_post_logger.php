<?php

$logfile = '/var/log/apache2/access_with_body.log';
date_default_timezone_set('UTC');
$time = date('d/M/Y:H:i:s O'); // 24/Oct/2025:04:07:05 +0000
$ip = $_SERVER['REMOTE_ADDR'] ?? '-';
$user = '-';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$uri = $_SERVER['REQUEST_URI'] ?? '/';
$protocol = $_SERVER['SERVER_PROTOCOL'] ?? 'HTTP/1.1';
$request_line = "$method $uri $protocol";
$status = $_SERVER['REDIRECT_STATUS'] ?? '-';
$bytes = '-';
$referer = $_SERVER['HTTP_REFERER'] ?? '-';
$ua = $_SERVER['HTTP_USER_AGENT'] ?? '-';

// raw body
$raw = file_get_contents('php://input');
if ($raw === '') {
    $body_repr = '(empty)';
} else {
    $max = 8000;
    $body_repr = strlen($raw) > $max ? substr($raw,0,$max).'...[truncated]' : $raw;
    // remove newlines to keep one-line log
    $body_repr = str_replace(array("\r\n","\r","\n"), ' ', $body_repr);
    $body_repr = addslashes($body_repr);
}

$line = sprintf('%s - %s [%s] "%s" %s %s "%s" "%s" BODY:"%s"%s',
    $ip,
    $user,
    $time,
    $request_line,
    $status,
    $bytes,
    str_replace('"',"'", $referer),
    str_replace('"',"'", $ua),
    $body_repr,
    PHP_EOL
);

file_put_contents($logfile, $line, FILE_APPEND | LOCK_EX);
?>
