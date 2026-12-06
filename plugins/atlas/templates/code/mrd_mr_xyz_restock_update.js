/**
 * @NApiVersion 2.1
 * @NScriptType MapReduceScript
 * @NModuleScope SameAccount
 */

/**
 * MRD | Restock Flag Update MR
 *
 * Purpose
 * -------
 * Sets the restock flag on the item receipt lines that a saved search identifies.
 * Records that fail are flagged in an error field so they drop out of the search
 * until someone clears the field.
 *
 * Flow
 * ----
 * getInputData  - runs the configured saved search (one row per item receipt line).
 * map           - collapses lines to one key per item receipt internal ID.
 * reduce        - loads the item receipt once, updates its lines, saves once.
 * summarize     - logs input/map/reduce errors and run totals.
 *
 * Script Parameters
 * -----------------
 * custscript_mrd_xyz_search   (List/Record - Saved Search)
 *     Item receipt line search. Columns must be labeled: internal_id, line_id.
 */
define(['N/error', 'N/record', 'N/runtime', 'SuiteScripts/Meridian/CommonFunctions/mrd_common_functions'],
    (error, record, runtime, meridianFunctions) => {

    const PARAM_SEARCH = 'custscript_mrd_xyz_search';
    const FIELD_ERROR = 'custbody_mrd_xyz_error';
    const MAX_ERROR_LENGTH = 3900;

    // ------------------------------------------------------------------
    // Shared helpers
    // ------------------------------------------------------------------

    /**
     * Reads and validates all script parameters for the current deployment.
     * @returns {{searchId: string}}
     */
    const getScriptParams = () => {
        const script = runtime.getCurrentScript();
        const params = {
            searchId: script.getParameter({ name: PARAM_SEARCH })
        };

        const missing = Object.keys(params).filter((key) => meridianFunctions.isNullOrEmpty(params[key]));
        if (missing.length) {
            throw error.create({
                name: 'MRD_XYZ_MISSING_PARAM',
                message: `Missing required script parameter(s): ${missing.join(', ')}. Set them on the MR deployment.`,
                notifyOff: false
            });
        }
        return params;
    };

    /**
     * Writes the failure to the record's error field so it drops out of the queue search.
     * Clearing the field makes the record eligible again.
     * @param {string|number} recordId
     * @param {Error} e
     */
    const flagRecordError = (recordId, e) => {
        try {
            record.submitFields({
                type: record.Type.ITEM_RECEIPT,
                id: recordId,
                values: { [FIELD_ERROR]: String(e.message || e).substring(0, MAX_ERROR_LENGTH) },
                options: { enableSourcing: false, ignoreMandatoryFields: true }
            });
        } catch (flagError) {
            log.error('Error flagging record', { recordId, error: flagError.message });
        }
    };

    // ------------------------------------------------------------------
    // getInputData
    // ------------------------------------------------------------------

    /**
     * @param {Object} inputContext
     * @returns {Array} saved search rows as plain objects (<label>_value / <label>_text keys)
     */
    const getInputData = (inputContext) => {
        try {
            const params = getScriptParams();
            const results = meridianFunctions.getSavedSearchData(params.searchId);
            log.audit('Rows returned by search', { searchId: params.searchId, rows: results.length });
            return results;
        } catch (e) {
            log.error('Error in getInputData Stage', e);
            throw e;
        }
    };

    // ------------------------------------------------------------------
    // map
    // ------------------------------------------------------------------

    /**
     * Groups search rows (lines) by the internal ID of the record that will be saved.
     * @param {Object} mapContext
     */
    const map = (mapContext) => {
        try {
            // internal_id_value is the saved search column label + _value
            const result = JSON.parse(mapContext.value);

            if (meridianFunctions.isNullOrEmpty(result.internal_id_value) || meridianFunctions.isNullOrEmpty(result.line_id_value)) {
                log.error('Error in Map Stage', `Row is missing internal_id or line_id: ${mapContext.value}`);
                return;
            }

            mapContext.write({ key: result.internal_id_value, value: result.line_id_value });
        } catch (e) {
            log.error('Error in Map Stage', e);
        }
    };

    // ------------------------------------------------------------------
    // reduce
    // ------------------------------------------------------------------

    /**
     * One load and one save per record. Failures are logged, flagged on the record and rethrown so summarize counts them.
     * @param {Object} reduceContext
     */
    const reduce = (reduceContext) => {
        const recordId = reduceContext.key;

        try {
            const rec = record.load({ type: record.Type.ITEM_RECEIPT, id: recordId, isDynamic: false });
            const lineCount = rec.getLineCount({ sublistId: 'item' });
            let updated = false;

            reduceContext.values.forEach((lineId) => {
                // NetSuite line IDs are 1-based, sublist indexes are 0-based
                const lineNum = parseInt(lineId, 10) - 1;

                if (lineNum >= 0 && lineNum < lineCount) {
                    rec.setSublistValue({ sublistId: 'item', fieldId: 'restock', line: lineNum, value: true });
                    updated = true;
                } else {
                    log.error('Error in Reduce Stage', `Line index ${lineNum} out of range for record ${recordId}`);
                }
            });

            if (updated) {
                rec.save({ enableSourcing: false, ignoreMandatoryFields: true });
                log.audit('Record updated', { recordId });
            }

            reduceContext.write({ key: recordId, value: 'OK' });
        } catch (e) {
            log.error('Error in Reduce Stage', { recordId, error: e.message });
            flagRecordError(recordId, e);
            // Rethrow with context so summarize counts the failure; the run continues with other keys.
            throw new Error(`Error processing record ID ${recordId}: ${e.message}`);
        }
    };

    // ------------------------------------------------------------------
    // summarize
    // ------------------------------------------------------------------

    /**
     * Logs getInputData/map/reduce errors and a run-totals audit entry.
     * @param {Object} summary
     */
    const summarize = (summary) => {
        if (summary.inputSummary.error) {
            log.error({ title: 'getInputData error', details: summary.inputSummary.error });
        }

        let mapErrorCount = 0;
        summary.mapSummary.errors.iterator().each((key, err) => {
            mapErrorCount++;
            log.error({ title: 'Map error', details: JSON.stringify({ key, err }) });
            return true;
        });

        let reduceErrorCount = 0;
        summary.reduceSummary.errors.iterator().each((key, err) => {
            reduceErrorCount++;
            log.error({ title: 'Reduce error', details: JSON.stringify({ key, err }) });
            return true;
        });

        let succeeded = 0;
        summary.output.iterator().each(() => {
            succeeded++;
            return true;
        });

        log.audit({
            title: 'Run totals',
            details: JSON.stringify({
                succeeded,
                mapErrors: mapErrorCount,
                reduceErrors: reduceErrorCount,
                usage: summary.usage,
                concurrency: summary.concurrency,
                seconds: summary.seconds,
                yields: summary.yields
            })
        });
    };

    return { getInputData, map, reduce, summarize };
});
