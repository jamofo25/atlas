/**
 * @NApiVersion 2.1
 * @NScriptType ScheduledScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Token Refresh SS
 *
 * Purpose
 * -------
 * Single-unit job (no per-record loop, so it is a Scheduled script and not Map/Reduce).
 * Exchanges the stored refresh token for a short-lived access token and writes it back to
 * the token store custom record. Runs hourly.
 *
 * Flow
 * ----
 * execute - reads parameters, loads the token store record, calls the token endpoint,
 *           writes the new access token. Any failure is logged and rethrown so the
 *           deployment run shows as failed and notifies the script owner.
 *
 * Script Parameters
 * -----------------
 * custscript_mrd_xyz_client_id      (Free-Form Text)
 *     OAuth client ID.
 * custscript_mrd_xyz_token_record   (Free-Form Text)
 *     Internal ID of the token store record (customrecord_mrd_xyz_token).
 */
define(['N/error', 'N/https', 'N/record', 'N/runtime'], (error, https, record, runtime) => {

    const PARAM_CLIENT_ID = 'custscript_mrd_xyz_client_id';
    const PARAM_TOKEN_RECORD = 'custscript_mrd_xyz_token_record';

    const TOKEN_STORE_TYPE = 'customrecord_mrd_xyz_token';
    const FIELD_CLIENT_SECRET = 'custrecord_mrd_xyz_client_secret';
    const FIELD_REFRESH_TOKEN = 'custrecord_mrd_xyz_refresh_token';
    const FIELD_ACCESS_TOKEN = 'custrecord_mrd_xyz_access_token';

    // Public API endpoint of the token service (a code constant per the configuration rules)
    const TOKEN_ENDPOINT = 'https://auth.example.com/oauth2/token';

    /**
     * Reads and validates all script parameters for the current deployment.
     * @returns {{clientId: string, tokenRecordId: string}}
     */
    const getScriptParams = () => {
        const script = runtime.getCurrentScript();
        const params = {
            clientId: String(script.getParameter({ name: PARAM_CLIENT_ID }) || '').trim(),
            tokenRecordId: script.getParameter({ name: PARAM_TOKEN_RECORD })
        };

        const missing = Object.keys(params).filter((key) => !params[key]);
        if (missing.length) {
            throw error.create({
                name: 'MRD_XYZ_MISSING_PARAM',
                message: `Missing required script parameter(s): ${missing.join(', ')}.`,
                notifyOff: false
            });
        }
        return params;
    };

    /**
     * @param {Object} scriptContext
     * @param {string} scriptContext.type - The context in which the script is executed
     */
    const execute = (scriptContext) => {
        try {
            const params = getScriptParams();

            const tokenStore = record.load({ type: TOKEN_STORE_TYPE, id: params.tokenRecordId, isDynamic: false });
            const clientSecret = String(tokenStore.getValue({ fieldId: FIELD_CLIENT_SECRET }) || '').trim();
            const refreshToken = String(tokenStore.getValue({ fieldId: FIELD_REFRESH_TOKEN }) || '').trim();
            if (!clientSecret || !refreshToken) {
                throw new Error('Token store record is missing the client secret or the refresh token.');
            }

            const body = [
                `client_id=${encodeURIComponent(params.clientId)}`,
                `client_secret=${encodeURIComponent(clientSecret)}`,
                `refresh_token=${encodeURIComponent(refreshToken)}`,
                'grant_type=refresh_token'
            ].join('&');

            const response = https.post({
                url: TOKEN_ENDPOINT,
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body
            });
            const responseBody = JSON.parse(response.body);

            if (!responseBody.access_token) {
                // Never log the response body: it can contain secrets.
                throw new Error(`Token exchange failed with HTTP ${response.code}.`);
            }

            record.submitFields({
                type: TOKEN_STORE_TYPE,
                id: params.tokenRecordId,
                values: { [FIELD_ACCESS_TOKEN]: responseBody.access_token },
                options: { enableSourcing: false, ignoreMandatoryFields: true }
            });
            log.audit('Access token refreshed', { tokenRecordId: params.tokenRecordId });
        } catch (e) {
            log.error('Error in execute', e);
            throw e;
        }
    };

    return { execute };
});
