# Completion is local. Never run t7, sudo or a device query on Tab.
_t7_complete() {
    local cur=${COMP_WORDS[COMP_CWORD]} prev=${COMP_WORDS[COMP_CWORD-1]}
    local options='--help --lang --verbose --quiet' choice='--device --serial'
    local modes='--execute --dry-run --allow-unverified-model' words
    case "$prev" in
        --lang) words='ko en' ;;
        -d|--device|-s|--serial|--date|--last) COMPREPLY=(); return ;;
        *) case "${COMP_WORDS[1]}" in
            list) words="$options --json --serial" ;;
            logs) words="$options --json $choice --date --last" ;;
            info) words="$options --json $choice" ;;
            status) words="$options --json $choice $modes --save-results --protection" ;;
            smart) words="$options --json $choice $modes --all" ;;
            password)
                words="$options $choice $modes --save-results"
                case "${COMP_WORDS[2]}" in
                    enable|disable|change) words+=" --json" ;;
                    *) words+=" enable disable change" ;;
                esac ;;
            diagnostics)
                case "${COMP_WORDS[2]}" in
                    doctor) words="$options --json" ;;
                    probe) words="$options --json $choice $modes --save-results" ;;
                    *) words='doctor probe --help' ;;
                esac ;;
            unlock|probe|probe-default-credential|*-password) words="$options --json $choice $modes --save-results" ;;
            *) words="list info status unlock password smart logs diagnostics probe-default-credential --help --version --lang" ;;
        esac ;;
    esac
    mapfile -t COMPREPLY < <(compgen -W "$words" -- "$cur")
}
complete -F _t7_complete t7
