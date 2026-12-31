complete -c t7 -f
complete -c t7 -n __fish_use_subcommand -a 'list info status unlock password smart logs diagnostics probe-default-credential'
complete -c t7 -n __fish_use_subcommand -s V -l version
complete -c t7 -n '__fish_seen_subcommand_from password; and not __fish_seen_subcommand_from enable change disable' -a 'enable change disable'
complete -c t7 -n '__fish_seen_subcommand_from diagnostics; and not __fish_seen_subcommand_from doctor probe' -a 'doctor probe'
complete -c t7 -s h -l help
complete -c t7 -l lang -x -a 'ko en'
complete -c t7 -s q -l quiet
complete -c t7 -s v -l verbose
complete -c t7 -n 'not __fish_seen_subcommand_from password; or __fish_seen_subcommand_from enable change disable' -s j -l json
set -l operations 'status unlock password probe probe-default-credential set-password change-password remove-password'
complete -c t7 -n "__fish_seen_subcommand_from $operations info logs smart list" -s s -l serial -x
complete -c t7 -n "__fish_seen_subcommand_from $operations info logs smart" -s d -l device -x
for option in dry-run execute allow-unverified-model
    complete -c t7 -n "__fish_seen_subcommand_from $operations smart" -l $option
end
complete -c t7 -n "__fish_seen_subcommand_from $operations" -l save-results
complete -c t7 -n '__fish_seen_subcommand_from status' -l protection
complete -c t7 -n '__fish_seen_subcommand_from smart' -l all
complete -c t7 -n '__fish_seen_subcommand_from logs' -l date -x
complete -c t7 -n '__fish_seen_subcommand_from logs' -l last -x
